from typing import List
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user, hash_password, log_audit, require_admin
from database import get_db
from models import AuditLog, Notification, User
from schemas import UserOut, UserRegister, UserUpdate

router = APIRouter(tags=["Users & Notifications"])


@router.get("/api/users", response_model=List[UserOut])
def list_users(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return [UserOut.model_validate(u) for u in db.query(User).order_by(User.id.asc()).all()]


@router.post("/api/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    request: Request,
    payload: UserRegister,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    email_norm = payload.email.strip().lower()
    if db.query(User).filter(User.email == email_norm).first():
        raise HTTPException(status_code=409, detail="Email already registered")
    user = User(
        full_name=payload.full_name.strip(),
        email=email_norm,
        password_hash=hash_password(payload.password),
        role=payload.role,
        job_title=payload.job_title,
        phone=payload.phone,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    log_audit(
        db,
        action="admin.create_user",
        resource_type="user",
        resource_id=str(user.id),
        user_id=admin.id,
        details={"email": user.email, "role": user.role},
        request=request,
    )
    return UserOut.model_validate(user)


@router.put("/api/users/{user_id}", response_model=UserOut)
def update_user(
    user_id: int,
    request: Request,
    payload: UserUpdate,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    for field in ("full_name", "job_title", "phone", "role", "is_active"):
        val = getattr(payload, field)
        if val is not None:
            setattr(user, field, val)
    db.commit()
    db.refresh(user)
    log_audit(
        db,
        action="admin.update_user",
        resource_type="user",
        resource_id=str(user.id),
        user_id=admin.id,
        details=payload.model_dump(exclude_none=True),
        request=request,
    )
    return UserOut.model_validate(user)


@router.delete("/api/users/{user_id}")
def delete_user(
    user_id: int,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    if user_id == admin.id:
        raise HTTPException(status_code=400, detail="Cannot delete your own admin account")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    db.delete(user)
    db.commit()
    log_audit(
        db,
        action="admin.delete_user",
        resource_type="user",
        resource_id=str(user_id),
        user_id=admin.id,
        request=request,
    )
    return {"status": "ok", "deleted_id": user_id}


@router.get("/api/notifications")
def list_notifications(
    unread_only: bool = False,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Notification).filter(Notification.user_id == current_user.id)
    if unread_only:
        q = q.filter(Notification.is_read == False)  # noqa: E712
    items = q.order_by(Notification.created_at.desc()).limit(50).all()
    unread_count = (
        db.query(Notification)
        .filter(Notification.user_id == current_user.id, Notification.is_read == False)  # noqa: E712
        .count()
    )
    return {
        "unread_count": unread_count,
        "items": [
            {
                "id": n.id,
                "title": n.title,
                "message": n.message,
                "category": n.category,
                "is_read": n.is_read,
                "link": n.link,
                "created_at": n.created_at.isoformat(),
            }
            for n in items
        ],
    }


@router.put("/api/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    n = (
        db.query(Notification)
        .filter(Notification.id == notification_id, Notification.user_id == current_user.id)
        .first()
    )
    if not n:
        raise HTTPException(status_code=404, detail="Notification not found")
    n.is_read = True
    db.commit()
    return {"status": "ok"}


@router.put("/api/notifications/read-all")
def mark_all_notifications_read(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    db.query(Notification).filter(
        Notification.user_id == current_user.id, Notification.is_read == False  # noqa: E712
    ).update({"is_read": True})
    db.commit()
    return {"status": "ok"}


@router.get("/api/audit-logs")
def get_audit_logs(
    limit: int = 100,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(min(limit, 500)).all()
    return [
        {
            "id": l.id,
            "user_id": l.user_id,
            "action": l.action,
            "resource_type": l.resource_type,
            "resource_id": l.resource_id,
            "details": l.details_json,
            "ip_address": l.ip_address,
            "created_at": l.created_at.isoformat(),
        }
        for l in logs
    ]
