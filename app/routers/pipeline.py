from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.security import get_current_user, log_audit
from database import get_db
from models import (
    Campaign,
    Interaction,
    Lead,
    Notification,
    PipelineHistory,
    PipelineStage,
    User,
)
from schemas import CampaignCreate, CampaignUpdate, PipelineStageMoveRequest

router = APIRouter(tags=["Sales Pipeline & Campaigns"])


@router.get("/api/pipeline")
def get_pipeline_board(
    assigned_to_id: Optional[int] = None,
    temperature: Optional[str] = None,
    search: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stages = db.query(PipelineStage).order_by(PipelineStage.order_index.asc()).all()
    q = db.query(Lead)
    if current_user.role != "admin":
        q = q.filter(or_(Lead.assigned_to_id == current_user.id, Lead.assigned_to_id.is_(None)))
    if assigned_to_id is not None:
        q = q.filter(Lead.assigned_to_id == assigned_to_id)
    if temperature:
        q = q.filter(Lead.status.ilike(temperature))
    if search:
        pat = f"%{search.strip()}%"
        q = q.filter(or_(Lead.name.ilike(pat), Lead.company.ilike(pat), Lead.email.ilike(pat)))

    leads = q.order_by(Lead.score.desc()).all()
    grouped = {s.name: [] for s in stages}
    for lead in leads:
        stage_key = lead.pipeline_stage if lead.pipeline_stage in grouped else "New Lead"
        grouped.setdefault(stage_key, []).append(
            {
                "id": lead.id,
                "name": lead.name,
                "email": lead.email,
                "company": lead.company,
                "job_title": lead.job_title,
                "score": lead.score,
                "status": lead.status,
                "priority": lead.priority,
                "pipeline_stage": lead.pipeline_stage,
                "deal_value": lead.deal_value,
                "expected_close_date": lead.expected_close_date.isoformat()
                if lead.expected_close_date
                else None,
                "assigned_to_id": lead.assigned_to_id,
                "assigned_to_name": lead.assigned_to.full_name if lead.assigned_to else None,
                "won_reason": lead.won_reason,
                "lost_reason": lead.lost_reason,
            }
        )

    columns = []
    total_pipeline_value = 0.0
    won_value = 0.0
    for s in stages:
        stage_leads = grouped.get(s.name, [])
        stage_value = sum(float(l["deal_value"] or 0.0) for l in stage_leads)
        if not s.is_closed_lost:
            total_pipeline_value += stage_value
        if s.is_closed_won:
            won_value += stage_value
        columns.append(
            {
                "id": s.id,
                "name": s.name,
                "order_index": s.order_index,
                "color": s.color,
                "is_closed_won": s.is_closed_won,
                "is_closed_lost": s.is_closed_lost,
                "count": len(stage_leads),
                "total_value": round(stage_value, 2),
                "leads": stage_leads,
            }
        )

    return {
        "stages": columns,
        "summary": {
            "total_deals": len(leads),
            "active_pipeline_value": round(total_pipeline_value, 2),
            "won_value": round(won_value, 2),
        },
    }


@router.put("/api/pipeline/{lead_id}/stage")
def move_lead_stage(
    lead_id: int,
    request: Request,
    payload: PipelineStageMoveRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    if current_user.role != "admin" and lead.assigned_to_id not in (None, current_user.id):
        raise HTTPException(status_code=403, detail="Not authorized to update this lead")

    valid_stage = db.query(PipelineStage).filter(PipelineStage.name == payload.to_stage).first()
    if not valid_stage:
        raise HTTPException(status_code=400, detail=f"Invalid pipeline stage: '{payload.to_stage}'")

    from_stage = lead.pipeline_stage
    lead.pipeline_stage = valid_stage.name
    if payload.deal_value is not None:
        lead.deal_value = payload.deal_value
    if payload.expected_close_date is not None:
        lead.expected_close_date = payload.expected_close_date
    if valid_stage.is_closed_won and payload.reason:
        lead.won_reason = payload.reason
    if valid_stage.is_closed_lost and payload.reason:
        lead.lost_reason = payload.reason

    history = PipelineHistory(
        lead_id=lead.id,
        from_stage=from_stage,
        to_stage=valid_stage.name,
        changed_by_id=current_user.id,
        deal_value=lead.deal_value,
        reason=payload.reason,
    )
    db.add(history)
    db.add(
        Interaction(
            lead_id=lead.id,
            user_id=current_user.id,
            interaction_type="stage_change",
            title=f"Stage Changed: {from_stage} → {valid_stage.name}",
            content=payload.reason or f"Moved by {current_user.full_name}. Deal value: ${lead.deal_value:,.2f}",
        )
    )
    if valid_stage.is_closed_won:
        db.add(
            Notification(
                user_id=lead.assigned_to_id or current_user.id,
                title=f"Deal Won: {lead.name}",
                message=f"Congratulations! {lead.name} moved to Won (${lead.deal_value:,.2f}).",
                category="pipeline",
                link=f"/leads/{lead.id}",
            )
        )

    db.commit()
    db.refresh(lead)

    log_audit(
        db,
        action="pipeline.move_stage",
        resource_type="lead",
        resource_id=str(lead.id),
        user_id=current_user.id,
        details={"from": from_stage, "to": valid_stage.name, "deal_value": lead.deal_value},
        request=request,
    )
    return {
        "status": "ok",
        "lead_id": lead.id,
        "from_stage": from_stage,
        "to_stage": lead.pipeline_stage,
        "deal_value": lead.deal_value,
    }


@router.get("/api/pipeline/analytics")
def get_pipeline_analytics(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stages = db.query(PipelineStage).order_by(PipelineStage.order_index.asc()).all()
    q = db.query(Lead)
    if current_user.role != "admin":
        q = q.filter(or_(Lead.assigned_to_id == current_user.id, Lead.assigned_to_id.is_(None)))
    leads = q.all()

    total = len(leads)
    won = [l for l in leads if l.pipeline_stage == "Won"]
    lost = [l for l in leads if l.pipeline_stage == "Lost"]
    closed_count = len(won) + len(lost)
    win_rate = round((len(won) / closed_count) * 100, 1) if closed_count else 0.0

    stage_metrics = []
    for s in stages:
        s_leads = [l for l in leads if l.pipeline_stage == s.name]
        s_val = sum(float(l.deal_value or 0.0) for l in s_leads)
        stage_metrics.append(
            {
                "stage": s.name,
                "color": s.color,
                "count": len(s_leads),
                "share_pct": round((len(s_leads) / total) * 100, 1) if total else 0.0,
                "total_value": round(s_val, 2),
                "avg_deal_value": round(s_val / len(s_leads), 2) if s_leads else 0.0,
            }
        )

    transitions_count = db.query(PipelineHistory).count()
    active_deals = [l for l in leads if l.pipeline_stage not in ("Won", "Lost")]
    avg_active_value = (
        round(sum(float(l.deal_value or 0.0) for l in active_deals) / len(active_deals), 2)
        if active_deals
        else 0.0
    )

    return {
        "total_deals": total,
        "active_deals": len(active_deals),
        "won_deals": len(won),
        "lost_deals": len(lost),
        "win_rate_of_closed": win_rate,
        "avg_active_deal_value": avg_active_value,
        "won_revenue": round(sum(float(l.deal_value or 0.0) for l in won), 2),
        "lost_value": round(sum(float(l.deal_value or 0.0) for l in lost), 2),
        "total_stage_transitions": transitions_count,
        "stages": stage_metrics,
    }


@router.get("/api/pipeline/{lead_id}/history")
def get_lead_pipeline_history(
    lead_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(PipelineHistory)
        .filter(PipelineHistory.lead_id == lead_id)
        .order_by(PipelineHistory.changed_at.desc())
        .all()
    )
    return [
        {
            "id": r.id,
            "from_stage": r.from_stage,
            "to_stage": r.to_stage,
            "deal_value": r.deal_value,
            "reason": r.reason,
            "changed_at": r.changed_at.isoformat(),
        }
        for r in rows
    ]


# ============================================================
# CAMPAIGNS
# ============================================================
@router.get("/api/campaigns")
def list_campaigns(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    campaigns = db.query(Campaign).order_by(Campaign.created_at.desc()).all()
    result = []
    for c in campaigns:
        leads = db.query(Lead).filter(Lead.campaign_id == c.id).all()
        hot = sum(1 for l in leads if l.status == "Hot")
        won = sum(1 for l in leads if l.pipeline_stage == "Won")
        val = sum(float(l.deal_value or 0) for l in leads if l.pipeline_stage != "Lost")
        result.append(
            {
                "id": c.id,
                "name": c.name,
                "description": c.description,
                "channel": c.channel,
                "status": c.status,
                "target_audience": c.target_audience,
                "budget": c.budget,
                "start_date": c.start_date.isoformat() if c.start_date else None,
                "end_date": c.end_date.isoformat() if c.end_date else None,
                "lead_count": len(leads),
                "hot_leads": hot,
                "won_deals": won,
                "pipeline_value": round(val, 2),
                "conversion_rate": round((won / len(leads)) * 100, 1) if leads else 0.0,
                "created_at": c.created_at.isoformat(),
            }
        )
    return result


@router.post("/api/campaigns", status_code=status.HTTP_201_CREATED)
def create_campaign(
    payload: CampaignCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    c = Campaign(
        name=payload.name.strip(),
        description=payload.description,
        channel=payload.channel,
        status=payload.status,
        target_audience=payload.target_audience,
        budget=payload.budget,
        start_date=payload.start_date,
        end_date=payload.end_date,
        created_by_id=current_user.id,
    )
    db.add(c)
    db.commit()
    db.refresh(c)
    return {"id": c.id, "name": c.name, "status": c.status, "channel": c.channel}


@router.put("/api/campaigns/{campaign_id}")
def update_campaign(
    campaign_id: int,
    payload: CampaignUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    c = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Campaign not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(c, k, v)
    db.commit()
    db.refresh(c)
    return {"status": "ok", "id": c.id, "name": c.name}


@router.delete("/api/campaigns/{campaign_id}")
def delete_campaign(
    campaign_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    c = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Campaign not found")
    db.delete(c)
    db.commit()
    return {"status": "ok", "deleted_id": campaign_id}
