from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ai_generator import AIGenerator
from app.core.security import get_current_user, log_audit, require_admin
from database import get_db
from models import (
    Activity,
    FollowUpSequence,
    Interaction,
    Lead,
    Message,
    Notification,
    User,
)
from schemas import (
    ActivityCreate,
    ActivityUpdate,
    SequenceCreate,
    SequenceEnrollRequest,
)

router = APIRouter(tags=["Follow-Up Automation & Activities"])


def _utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _activity_to_dict(a: Activity):
    return {
        "id": a.id,
        "lead_id": a.lead_id,
        "lead_name": a.lead.name if a.lead else None,
        "lead_email": a.lead.email if a.lead else None,
        "lead_opted_out": a.lead.opted_out if a.lead else False,
        "assigned_to_id": a.assigned_to_id,
        "sequence_id": a.sequence_id,
        "activity_type": a.activity_type,
        "channel": a.channel,
        "title": a.title,
        "description": a.description,
        "draft_message": a.draft_message,
        "due_date": a.due_date.isoformat(),
        "is_overdue": a.status in ("pending", "approved") and a.due_date < _utcnow(),
        "status": a.status,
        "requires_approval": a.requires_approval,
        "approved_by_id": a.approved_by_id,
        "approved_at": a.approved_at.isoformat() if a.approved_at else None,
        "customer_responded": a.customer_responded,
        "response_notes": a.response_notes,
        "completed_at": a.completed_at.isoformat() if a.completed_at else None,
        "created_at": a.created_at.isoformat(),
    }


@router.get("/api/activities")
def list_activities(
    status_filter: Optional[str] = None,
    lead_id: Optional[int] = None,
    overdue_only: bool = False,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Activity)
    if current_user.role != "admin":
        q = q.filter(or_(Activity.assigned_to_id == current_user.id, Activity.assigned_to_id.is_(None)))
    if status_filter:
        q = q.filter(Activity.status == status_filter)
    if lead_id is not None:
        q = q.filter(Activity.lead_id == lead_id)
    if overdue_only:
        q = q.filter(Activity.status.in_(["pending", "approved"]), Activity.due_date < _utcnow())

    items = q.order_by(Activity.due_date.asc()).limit(200).all()
    return [_activity_to_dict(a) for a in items]


@router.post("/api/activities", status_code=status.HTTP_201_CREATED)
def create_activity(
    request: Request,
    payload: ActivityCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lead = db.query(Lead).filter(Lead.id == payload.lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    if lead.opted_out and payload.channel in ("email", "whatsapp", "linkedin"):
        raise HTTPException(
            status_code=400,
            detail="Cannot schedule outbound follow-up: this lead has opted out of outreach.",
        )

    act = Activity(
        lead_id=lead.id,
        assigned_to_id=payload.assigned_to_id or current_user.id,
        activity_type=payload.activity_type,
        channel=payload.channel,
        title=payload.title.strip(),
        description=payload.description,
        draft_message=payload.draft_message,
        due_date=payload.due_date.replace(tzinfo=None) if payload.due_date.tzinfo else payload.due_date,
        status="pending",
        requires_approval=payload.requires_approval,
    )
    db.add(act)
    db.add(
        Notification(
            user_id=act.assigned_to_id or current_user.id,
            title=f"Follow-up Scheduled: {lead.name}",
            message=f"{act.title} is scheduled for {act.due_date.strftime('%Y-%m-%d %H:%M UTC')}.",
            category="followup",
            link="/activities",
        )
    )
    db.commit()
    db.refresh(act)

    log_audit(
        db,
        action="activity.create",
        resource_type="activity",
        resource_id=str(act.id),
        user_id=current_user.id,
        request=request,
    )
    return _activity_to_dict(act)


@router.put("/api/activities/{activity_id}")
def update_activity(
    activity_id: int,
    payload: ActivityUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    act = db.query(Activity).filter(Activity.id == activity_id).first()
    if not act:
        raise HTTPException(status_code=404, detail="Activity not found")

    updates = payload.model_dump(exclude_unset=True)
    if "due_date" in updates and updates["due_date"] and updates["due_date"].tzinfo:
        updates["due_date"] = updates["due_date"].replace(tzinfo=None)

    for k, v in updates.items():
        setattr(act, k, v)

    if updates.get("status") == "completed" and not act.completed_at:
        act.completed_at = _utcnow()
        db.add(
            Interaction(
                lead_id=act.lead_id,
                user_id=current_user.id,
                interaction_type="follow_up",
                title=f"Completed: {act.title}",
                content=act.response_notes or act.description or "Follow-up completed.",
            )
        )

    if updates.get("customer_responded") is True:
        db.add(
            Interaction(
                lead_id=act.lead_id,
                user_id=current_user.id,
                interaction_type="email",
                title="Customer Responded",
                content=act.response_notes or f"Customer responded to '{act.title}'.",
            )
        )

    db.commit()
    db.refresh(act)
    return _activity_to_dict(act)


@router.post("/api/activities/{activity_id}/approve")
def approve_activity(
    activity_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    act = db.query(Activity).filter(Activity.id == activity_id).first()
    if not act:
        raise HTTPException(status_code=404, detail="Activity not found")
    if act.lead and act.lead.opted_out:
        act.status = "cancelled"
        db.commit()
        raise HTTPException(
            status_code=400,
            detail="Lead opted out; activity has been cancelled instead of approved.",
        )

    act.status = "approved"
    act.approved_by_id = current_user.id
    act.approved_at = _utcnow()
    db.commit()
    db.refresh(act)
    log_audit(
        db,
        action="activity.approve",
        resource_type="activity",
        resource_id=str(act.id),
        user_id=current_user.id,
        request=request,
    )
    return _activity_to_dict(act)


@router.post("/api/activities/{activity_id}/generate-draft")
def generate_followup_draft(
    activity_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    act = db.query(Activity).filter(Activity.id == activity_id).first()
    if not act:
        raise HTTPException(status_code=404, detail="Activity not found")
    gen = AIGenerator(db).generate_outreach(
        lead_id=act.lead_id,
        channel="follow_up_email",
        tone="professional",
        length="medium",
        variations=1,
        custom_instructions=f"Follow-up context: {act.title}. {act.description or ''}",
    )
    if gen.get("variations"):
        v = gen["variations"][0]
        act.draft_message = f"Subject: {v.get('subject') or act.title}\n\n{v.get('body')}"
        db.commit()
        db.refresh(act)
    return _activity_to_dict(act)


@router.post("/api/activities/check-reminders")
def generate_due_reminders(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Generate notifications for upcoming/overdue follow-ups within the next 24 hours."""
    horizon = _utcnow() + timedelta(hours=24)
    due = (
        db.query(Activity)
        .filter(
            Activity.status.in_(["pending", "approved"]),
            Activity.due_date <= horizon,
        )
        .all()
    )
    created = 0
    for act in due:
        if act.lead and act.lead.opted_out:
            act.status = "cancelled"
            continue
        title = f"Due Follow-Up: {act.title}"
        exists = (
            db.query(Notification)
            .filter(
                Notification.user_id == (act.assigned_to_id or current_user.id),
                Notification.title == title,
                Notification.is_read == False,  # noqa: E712
            )
            .first()
        )
        if not exists:
            db.add(
                Notification(
                    user_id=act.assigned_to_id or current_user.id,
                    title=title,
                    message=f"Follow-up for {act.lead.name if act.lead else 'Lead'} due {act.due_date.strftime('%Y-%m-%d %H:%M')}.",
                    category="followup",
                    link="/activities",
                )
            )
            created += 1
    db.commit()
    return {"checked": len(due), "notifications_created": created}


@router.post("/api/activities/{activity_id}/send")
def send_approved_activity(
    activity_id: int,
    request: Request,
    provider: str = "smtp",
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Dispatch an approved follow-up activity through the integration adapter."""
    from app.routers.integrations import dispatch_email_message

    act = db.query(Activity).filter(Activity.id == activity_id).first()
    if not act:
        raise HTTPException(status_code=404, detail="Activity not found")
    if act.requires_approval and act.status != "approved":
        raise HTTPException(
            status_code=400,
            detail="Activity must be approved before sending externally.",
        )
    if not act.lead:
        raise HTTPException(status_code=404, detail="Associated lead not found")

    body = act.draft_message or act.description or f"Following up regarding: {act.title}"
    result = dispatch_email_message(
        db=db,
        current_user=current_user,
        lead=act.lead,
        subject=act.title,
        body=body,
        provider=provider,
        approved=True,
        channel="follow_up_email",
        request=request,
    )
    if result["status"] == "ok":
        act.status = "sent"
        act.completed_at = _utcnow()
        db.commit()
        db.refresh(act)

    return {"activity": _activity_to_dict(act), "delivery": result}


@router.delete("/api/activities/{activity_id}")
def delete_activity(
    activity_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    act = db.query(Activity).filter(Activity.id == activity_id).first()
    if not act:
        raise HTTPException(status_code=404, detail="Activity not found")
    db.delete(act)
    db.commit()
    return {"status": "ok", "deleted_id": activity_id}


# ============================================================
# FOLLOW-UP SEQUENCES
# ============================================================
@router.get("/api/sequences")
def list_sequences(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    seqs = db.query(FollowUpSequence).order_by(FollowUpSequence.id.asc()).all()
    return [
        {
            "id": s.id,
            "name": s.name,
            "description": s.description,
            "steps": s.steps_json or [],
            "is_active": s.is_active,
            "created_at": s.created_at.isoformat(),
        }
        for s in seqs
    ]


@router.post("/api/sequences", status_code=status.HTTP_201_CREATED)
def create_sequence(
    payload: SequenceCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    seq = FollowUpSequence(
        name=payload.name.strip(),
        description=payload.description,
        steps_json=[st.model_dump() for st in payload.steps],
        is_active=True,
        created_by_id=current_user.id,
    )
    db.add(seq)
    db.commit()
    db.refresh(seq)
    return {"id": seq.id, "name": seq.name, "description": seq.description, "steps": seq.steps_json}


@router.put("/api/sequences/{sequence_id}")
def update_sequence(
    sequence_id: int,
    payload: SequenceCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    seq = db.query(FollowUpSequence).filter(FollowUpSequence.id == sequence_id).first()
    if not seq:
        raise HTTPException(status_code=404, detail="Follow-up sequence not found")
    seq.name = payload.name.strip()
    seq.description = payload.description
    seq.steps_json = [st.model_dump() for st in payload.steps]
    db.commit()
    db.refresh(seq)
    return {"id": seq.id, "name": seq.name, "description": seq.description, "steps": seq.steps_json}


@router.delete("/api/sequences/{sequence_id}")
def delete_sequence(
    sequence_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    seq = db.query(FollowUpSequence).filter(FollowUpSequence.id == sequence_id).first()
    if not seq:
        raise HTTPException(status_code=404, detail="Follow-up sequence not found")
    db.delete(seq)
    db.commit()
    return {"status": "ok", "deleted_id": sequence_id}


@router.post("/api/sequences/{sequence_id}/enroll")
def enroll_lead_in_sequence(
    sequence_id: int,
    payload: SequenceEnrollRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    seq = db.query(FollowUpSequence).filter(FollowUpSequence.id == sequence_id).first()
    if not seq:
        raise HTTPException(status_code=404, detail="Follow-up sequence not found")
    lead = db.query(Lead).filter(Lead.id == payload.lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    if lead.opted_out:
        raise HTTPException(
            status_code=400,
            detail="Lead has opted out and cannot be enrolled in automated sequences.",
        )

    base_dt = payload.start_date.replace(tzinfo=None) if payload.start_date and payload.start_date.tzinfo else (payload.start_date or _utcnow())
    created_activities = []
    for step in seq.steps_json or []:
        due = base_dt + timedelta(days=int(step.get("day_offset", 1)))
        act = Activity(
            lead_id=lead.id,
            assigned_to_id=lead.assigned_to_id or current_user.id,
            sequence_id=seq.id,
            activity_type="follow_up",
            channel=step.get("channel", "email"),
            title=step.get("title", f"Day {step.get('day_offset', 1)} Follow-Up"),
            description=step.get("template_prompt", ""),
            due_date=due,
            status="pending",
            requires_approval=True,
        )
        db.add(act)
        db.flush()
        created_activities.append(_activity_to_dict(act))

    db.add(
        Interaction(
            lead_id=lead.id,
            user_id=current_user.id,
            interaction_type="system",
            title=f"Enrolled in Sequence: {seq.name}",
            content=f"Scheduled {len(created_activities)} follow-up steps (approval required before sending).",
        )
    )
    db.commit()
    return {
        "status": "ok",
        "sequence": seq.name,
        "lead_id": lead.id,
        "scheduled_count": len(created_activities),
        "activities": created_activities,
    }


@router.post("/api/sequences/cancel-for-lead/{lead_id}")
def cancel_lead_sequence(
    lead_id: int,
    mark_opted_out: bool = False,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    if mark_opted_out:
        lead.opted_out = True
    cancelled = (
        db.query(Activity)
        .filter(
            Activity.lead_id == lead.id,
            Activity.status.in_(["pending", "approved"]),
        )
        .update({"status": "cancelled"}, synchronize_session=False)
    )
    db.commit()
    return {"status": "ok", "lead_id": lead.id, "cancelled_activities": cancelled, "opted_out": lead.opted_out}
