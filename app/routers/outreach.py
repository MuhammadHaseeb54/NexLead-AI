from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ai_generator import AIGenerator
from app.core.security import get_current_user, log_audit
from database import get_db
from models import Interaction, Lead, Message, User
from schemas import MessageOut, OutreachGenerateRequest, OutreachSaveRequest

router = APIRouter(prefix="/api/outreach", tags=["Smart Outreach Generator"])


@router.post("/generate")
def generate_outreach(
    payload: OutreachGenerateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lead = db.query(Lead).filter(Lead.id == payload.lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    if current_user.role != "admin" and lead.assigned_to_id not in (None, current_user.id):
        raise HTTPException(status_code=403, detail="Not authorized to generate outreach for this lead")

    gen = AIGenerator(db)
    return gen.generate_outreach(
        lead_id=payload.lead_id,
        channel=payload.channel,
        tone=payload.tone,
        length=payload.length,
        variations=payload.variations,
        custom_instructions=payload.custom_instructions,
    )


@router.post("/save", response_model=MessageOut)
def save_outreach_message(
    request: Request,
    payload: OutreachSaveRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lead = db.query(Lead).filter(Lead.id == payload.lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    if current_user.role != "admin" and lead.assigned_to_id not in (None, current_user.id):
        raise HTTPException(status_code=403, detail="Not authorized to save outreach for this lead")

    msg = Message(
        lead_id=lead.id,
        user_id=current_user.id,
        sender="AI",
        channel=payload.channel,
        tone=payload.tone,
        length=payload.length,
        subject=payload.subject,
        content=payload.content,
        cta=payload.cta,
        status=payload.status,
    )
    db.add(msg)
    db.add(
        Interaction(
            lead_id=lead.id,
            user_id=current_user.id,
            interaction_type="outreach",
            title=f"Saved {payload.channel.replace('_', ' ').title()}",
            content=payload.subject or payload.content[:140],
        )
    )
    db.commit()
    db.refresh(msg)
    log_audit(
        db,
        action="outreach.save",
        resource_type="message",
        resource_id=str(msg.id),
        user_id=current_user.id,
        request=request,
    )
    return MessageOut.model_validate(msg)


@router.get("/history", response_model=List[MessageOut])
def get_outreach_history(
    lead_id: Optional[int] = None,
    channel: Optional[str] = None,
    limit: int = 50,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Message).join(Lead, Message.lead_id == Lead.id)
    if current_user.role != "admin":
        q = q.filter(or_(Lead.assigned_to_id == current_user.id, Lead.assigned_to_id.is_(None)))
    if lead_id is not None:
        q = q.filter(Message.lead_id == lead_id)
    if channel:
        q = q.filter(Message.channel == channel)
    items = q.order_by(Message.timestamp.desc()).limit(min(limit, 200)).all()
    return [MessageOut.model_validate(m) for m in items]


@router.delete("/{message_id}")
def delete_outreach_message(
    message_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    msg = db.query(Message).filter(Message.id == message_id).first()
    if not msg:
        raise HTTPException(status_code=404, detail="Message not found")
    db.delete(msg)
    db.commit()
    return {"status": "ok", "deleted_id": message_id}
