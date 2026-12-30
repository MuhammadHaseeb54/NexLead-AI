import math
from typing import Optional
from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, Response, UploadFile, status
from sqlalchemy import asc, desc, or_
from sqlalchemy.orm import Session

from app.core.security import get_current_user, log_audit, require_admin
from app.services.lead_service import export_leads_bytes, import_leads_from_file
from database import get_db
from models import (
    Activity,
    Interaction,
    Lead,
    LeadScore,
    Message,
    PipelineHistory,
    Prediction,
    SourceFile,
    User,
)
from rules_engine import SalesRuleEngine
from schemas import (
    BulkLeadAction,
    ImportSummary,
    InteractionOut,
    LeadCreate,
    LeadOut,
    LeadUpdate,
    NoteCreate,
    PaginatedLeads,
)

router = APIRouter(prefix="/api/leads", tags=["Leads & Customers"])


def _lead_to_out(lead: Lead) -> LeadOut:
    data = LeadOut.model_validate(lead)
    data.assigned_to_name = lead.assigned_to.full_name if lead.assigned_to else None
    return data


def _apply_rbac_scope(query, user: User):
    if user.role == "admin":
        return query
    return query.filter(or_(Lead.assigned_to_id == user.id, Lead.assigned_to_id.is_(None)))


def _get_accessible_lead(db: Session, lead_id: int, user: User) -> Lead:
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    if user.role != "admin" and lead.assigned_to_id not in (None, user.id):
        raise HTTPException(status_code=403, detail="Not authorized to access this lead")
    return lead


@router.get("", response_model=PaginatedLeads)
def list_leads(
    search: Optional[str] = None,
    temperature: Optional[str] = None,
    min_score: Optional[int] = Query(None, ge=0, le=100),
    max_score: Optional[int] = Query(None, ge=0, le=100),
    industry: Optional[str] = None,
    lead_source: Optional[str] = None,
    pipeline_stage: Optional[str] = None,
    assigned_to_id: Optional[int] = None,
    source_id: Optional[int] = None,
    campaign_id: Optional[int] = None,
    sort_by: str = Query("score", pattern="^(score|name|created_at|deal_value|company_size|updated_at)$"),
    sort_dir: str = Query("desc", pattern="^(asc|desc)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = _apply_rbac_scope(db.query(Lead), current_user)

    if search:
        pattern = f"%{search.strip()}%"
        q = q.filter(
            or_(
                Lead.name.ilike(pattern),
                Lead.email.ilike(pattern),
                Lead.company.ilike(pattern),
                Lead.job_title.ilike(pattern),
                Lead.industry.ilike(pattern),
                Lead.location.ilike(pattern),
            )
        )
    if temperature:
        q = q.filter(Lead.status.ilike(temperature))
    if min_score is not None:
        q = q.filter(Lead.score >= min_score)
    if max_score is not None:
        q = q.filter(Lead.score <= max_score)
    if industry:
        q = q.filter(Lead.industry.ilike(f"%{industry}%"))
    if lead_source:
        q = q.filter(Lead.lead_source.ilike(f"%{lead_source}%"))
    if pipeline_stage:
        q = q.filter(Lead.pipeline_stage == pipeline_stage)
    if assigned_to_id is not None:
        q = q.filter(Lead.assigned_to_id == assigned_to_id)
    if source_id is not None:
        q = q.filter(Lead.source_id == source_id)
    if campaign_id is not None:
        q = q.filter(Lead.campaign_id == campaign_id)

    total = q.count()
    sort_col = getattr(Lead, sort_by, Lead.score)
    order_fn = desc if sort_dir == "desc" else asc
    items = (
        q.order_by(order_fn(sort_col), desc(Lead.id))
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    return PaginatedLeads(
        items=[_lead_to_out(l) for l in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=max(1, math.ceil(total / page_size)),
    )


@router.get("/filters")
def get_filter_options(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = _apply_rbac_scope(db.query(Lead), current_user)
    industries = sorted({r[0] for r in q.with_entities(Lead.industry).distinct().all() if r[0]})
    sources = sorted({r[0] for r in q.with_entities(Lead.lead_source).distinct().all() if r[0]})
    stages = sorted({r[0] for r in q.with_entities(Lead.pipeline_stage).distinct().all() if r[0]})
    return {"industries": industries, "lead_sources": sources, "pipeline_stages": stages}


@router.post("", response_model=LeadOut, status_code=status.HTTP_201_CREATED)
def create_lead(
    request: Request,
    payload: LeadCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    email_norm = payload.email.strip().lower() if payload.email else None
    if email_norm:
        dup = db.query(Lead).filter(Lead.email == email_norm).first()
        if dup:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"A lead with email '{email_norm}' already exists (ID #{dup.id}).",
            )

    assigned_id = payload.assigned_to_id
    if assigned_id is None and current_user.role == "sales_rep":
        assigned_id = current_user.id

    lead = Lead(
        name=payload.name.strip(),
        email=email_norm,
        phone=payload.phone,
        company=payload.company,
        job_title=payload.job_title,
        company_size=payload.company_size,
        industry=payload.industry,
        website=payload.website,
        location=payload.location,
        lead_source=payload.lead_source or "Manual",
        budget=payload.budget,
        business_requirements=payload.business_requirements,
        assigned_to_id=assigned_id,
        campaign_id=payload.campaign_id,
        pipeline_stage=payload.pipeline_stage or "New Lead",
        deal_value=payload.deal_value or 0.0,
        expected_close_date=payload.expected_close_date,
    )
    db.add(lead)
    db.commit()
    db.refresh(lead)

    engine = SalesRuleEngine(db)
    engine.evaluate_lead(lead.id, include_ai_summary=False, persist_history=True)

    db.add(
        Interaction(
            lead_id=lead.id,
            user_id=current_user.id,
            interaction_type="system",
            title="Lead Created",
            content=f"Lead created by {current_user.full_name}. Initial score: {lead.score}/100 ({lead.status}).",
        )
    )
    db.commit()
    db.refresh(lead)

    log_audit(
        db,
        action="lead.create",
        resource_type="lead",
        resource_id=str(lead.id),
        user_id=current_user.id,
        request=request,
    )
    return _lead_to_out(lead)


@router.post("/import", response_model=ImportSummary)
async def import_leads(
    request: Request,
    file: UploadFile = File(...),
    campaign_id: Optional[int] = Query(None),
    assigned_to_id: Optional[int] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    effective_assignee = assigned_to_id or (
        current_user.id if current_user.role == "sales_rep" else None
    )
    summary = await import_leads_from_file(
        file=file,
        db=db,
        uploaded_by_id=current_user.id,
        campaign_id=campaign_id,
        assigned_to_id=effective_assignee,
    )
    log_audit(
        db,
        action="lead.import",
        resource_type="source_file",
        resource_id=str(summary["source_file_id"]),
        user_id=current_user.id,
        details={
            "filename": summary["filename"],
            "imported": summary["imported_records"],
            "duplicates": summary["duplicate_records"],
            "invalid": summary["invalid_records"],
        },
        request=request,
    )
    return ImportSummary(**summary)


@router.get("/export")
def export_leads(
    format: str = Query("csv", pattern="^(csv|xlsx)$"),
    temperature: Optional[str] = None,
    pipeline_stage: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = _apply_rbac_scope(db.query(Lead), current_user)
    if temperature:
        q = q.filter(Lead.status.ilike(temperature))
    if pipeline_stage:
        q = q.filter(Lead.pipeline_stage == pipeline_stage)
    leads = q.order_by(Lead.score.desc()).all()
    content, media_type, fname = export_leads_bytes(leads, fmt=format)
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@router.post("/bulk")
def bulk_lead_action(
    request: Request,
    payload: BulkLeadAction,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = _apply_rbac_scope(db.query(Lead).filter(Lead.id.in_(payload.lead_ids)), current_user)
    leads = q.all()
    if not leads:
        raise HTTPException(status_code=404, detail="No accessible leads matched the provided IDs")

    affected = 0
    if payload.action == "delete":
        for l in leads:
            db.delete(l)
            affected += 1
        db.commit()
    elif payload.action == "assign":
        for l in leads:
            l.assigned_to_id = payload.assigned_to_id
            affected += 1
        db.commit()
    elif payload.action == "stage":
        if not payload.pipeline_stage:
            raise HTTPException(status_code=400, detail="pipeline_stage is required for stage action")
        for l in leads:
            old_stage = l.pipeline_stage
            l.pipeline_stage = payload.pipeline_stage
            db.add(
                PipelineHistory(
                    lead_id=l.id,
                    from_stage=old_stage,
                    to_stage=payload.pipeline_stage,
                    changed_by_id=current_user.id,
                    deal_value=l.deal_value,
                    reason="Bulk stage update",
                )
            )
            affected += 1
        db.commit()
    elif payload.action == "campaign":
        for l in leads:
            l.campaign_id = payload.campaign_id
            affected += 1
        db.commit()
    elif payload.action == "rescore":
        engine = SalesRuleEngine(db)
        for l in leads:
            engine.evaluate_lead(l.id)
            affected += 1

    log_audit(
        db,
        action=f"lead.bulk_{payload.action}",
        resource_type="lead",
        user_id=current_user.id,
        details={"lead_ids": payload.lead_ids, "affected": affected},
        request=request,
    )
    return {"status": "ok", "action": payload.action, "affected": affected}


@router.get("/source-files")
def list_source_files(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    files = db.query(SourceFile).order_by(SourceFile.upload_date.desc()).all()
    return [
        {
            "id": f.id,
            "filename": f.filename,
            "file_type": f.file_type,
            "upload_date": f.upload_date.isoformat(),
            "lead_count": f.lead_count,
            "imported_count": f.imported_count,
            "duplicate_count": f.duplicate_count,
            "invalid_count": f.invalid_count,
        }
        for f in files
    ]


@router.delete("/source-files/{file_id}")
def delete_source_file(
    file_id: int,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    sf = db.query(SourceFile).filter(SourceFile.id == file_id).first()
    if not sf:
        raise HTTPException(status_code=404, detail="Source file not found")
    db.delete(sf)
    db.commit()
    return {"status": "ok", "deleted_id": file_id}


@router.get("/{lead_id}", response_model=LeadOut)
def get_lead(
    lead_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lead = _get_accessible_lead(db, lead_id, current_user)
    return _lead_to_out(lead)


@router.put("/{lead_id}", response_model=LeadOut)
def update_lead(
    lead_id: int,
    request: Request,
    payload: LeadUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lead = _get_accessible_lead(db, lead_id, current_user)
    old_stage = lead.pipeline_stage
    updates = payload.model_dump(exclude_unset=True)

    if "email" in updates and updates["email"]:
        updates["email"] = updates["email"].strip().lower()
        dup = db.query(Lead).filter(Lead.email == updates["email"], Lead.id != lead.id).first()
        if dup:
            raise HTTPException(status_code=409, detail="Another lead already uses this email")

    for k, v in updates.items():
        setattr(lead, k, v)

    if "pipeline_stage" in updates and updates["pipeline_stage"] != old_stage:
        db.add(
            PipelineHistory(
                lead_id=lead.id,
                from_stage=old_stage,
                to_stage=lead.pipeline_stage,
                changed_by_id=current_user.id,
                deal_value=lead.deal_value,
                reason=updates.get("won_reason") or updates.get("lost_reason") or "Stage updated",
            )
        )

    # Cancel pending follow-ups automatically if lead opted out
    if updates.get("opted_out") is True:
        db.query(Activity).filter(
            Activity.lead_id == lead.id,
            Activity.status.in_(["pending", "approved"]),
        ).update({"status": "cancelled"}, synchronize_session=False)

    db.commit()
    db.refresh(lead)

    # Re-evaluate score if scoring-relevant attributes changed
    if any(k in updates for k in ("job_title", "company_size", "email", "budget", "industry", "opted_out")):
        SalesRuleEngine(db).evaluate_lead(lead.id, include_ai_summary=False, persist_history=True)
        db.refresh(lead)

    log_audit(
        db,
        action="lead.update",
        resource_type="lead",
        resource_id=str(lead.id),
        user_id=current_user.id,
        details={"fields": list(updates.keys())},
        request=request,
    )
    return _lead_to_out(lead)


@router.delete("/{lead_id}")
def delete_lead(
    lead_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lead = _get_accessible_lead(db, lead_id, current_user)
    db.delete(lead)
    db.commit()
    log_audit(
        db,
        action="lead.delete",
        resource_type="lead",
        resource_id=str(lead_id),
        user_id=current_user.id,
        request=request,
    )
    return {"status": "ok", "deleted_id": lead_id}


@router.post("/{lead_id}/notes", response_model=InteractionOut, status_code=status.HTTP_201_CREATED)
def add_lead_note(
    lead_id: int,
    payload: NoteCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lead = _get_accessible_lead(db, lead_id, current_user)
    item = Interaction(
        lead_id=lead.id,
        user_id=current_user.id,
        interaction_type=payload.interaction_type,
        title=payload.title,
        content=payload.content,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return InteractionOut.model_validate(item)


@router.get("/{lead_id}/profile")
def get_customer_intelligence_profile(
    lead_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Module 9: Unified Customer Intelligence Profile & Chronological Timeline."""
    lead = _get_accessible_lead(db, lead_id, current_user)

    latest_score = (
        db.query(LeadScore)
        .filter(LeadScore.lead_id == lead.id)
        .order_by(LeadScore.evaluated_at.desc())
        .first()
    )
    if not latest_score:
        res = SalesRuleEngine(db).evaluate_lead(lead.id)
        latest_score = res["score_record"]

    messages = (
        db.query(Message)
        .filter(Message.lead_id == lead.id)
        .order_by(Message.timestamp.desc())
        .limit(50)
        .all()
    )
    interactions = (
        db.query(Interaction)
        .filter(Interaction.lead_id == lead.id)
        .order_by(Interaction.created_at.desc())
        .limit(50)
        .all()
    )
    pipeline_history = (
        db.query(PipelineHistory)
        .filter(PipelineHistory.lead_id == lead.id)
        .order_by(PipelineHistory.changed_at.desc())
        .all()
    )
    activities = (
        db.query(Activity)
        .filter(Activity.lead_id == lead.id)
        .order_by(Activity.due_date.asc())
        .all()
    )
    latest_prediction = (
        db.query(Prediction)
        .filter(Prediction.lead_id == lead.id)
        .order_by(Prediction.predicted_at.desc())
        .first()
    )

    # Build unified chronological timeline
    timeline = []
    for i in interactions:
        timeline.append(
            {
                "type": i.interaction_type,
                "title": i.title,
                "description": i.content,
                "timestamp": i.created_at.isoformat(),
            }
        )
    for m in messages:
        timeline.append(
            {
                "type": "message",
                "title": f"{m.sender} ({m.channel})" + (f": {m.subject}" if m.subject else ""),
                "description": m.content,
                "status": m.status,
                "timestamp": m.timestamp.isoformat(),
            }
        )
    for ph in pipeline_history:
        timeline.append(
            {
                "type": "stage_change",
                "title": f"Pipeline: {ph.from_stage or 'Start'} → {ph.to_stage}",
                "description": ph.reason or f"Deal value: ${ph.deal_value:,.2f}",
                "timestamp": ph.changed_at.isoformat(),
            }
        )
    for a in activities:
        timeline.append(
            {
                "type": "activity",
                "title": f"{a.title} ({a.status})",
                "description": a.description or f"Due {a.due_date.strftime('%Y-%m-%d')}",
                "timestamp": a.created_at.isoformat(),
            }
        )
    timeline.sort(key=lambda x: x["timestamp"], reverse=True)

    return {
        "lead": _lead_to_out(lead).model_dump(),
        "score_breakdown": {
            "total_score": latest_score.total_score,
            "temperature": latest_score.temperature,
            "qualification_status": latest_score.qualification_status,
            "purchase_intent": latest_score.purchase_intent,
            "customer_fit": latest_score.customer_fit,
            "estimated_value": latest_score.estimated_value,
            "priority": latest_score.priority,
            "positive_factors": latest_score.positive_factors or [],
            "negative_factors": latest_score.negative_factors or [],
            "recommended_action": latest_score.recommended_action,
            "ai_summary": latest_score.ai_summary,
            "evaluated_at": latest_score.evaluated_at.isoformat(),
        }
        if latest_score
        else None,
        "latest_prediction": {
            "model_name": latest_prediction.model_name,
            "conversion_probability": latest_prediction.conversion_probability,
            "confidence_level": latest_prediction.confidence_level,
            "contributing_features": latest_prediction.contributing_features,
            "is_fallback_rule_based": latest_prediction.is_fallback_rule_based,
            "predicted_at": latest_prediction.predicted_at.isoformat(),
        }
        if latest_prediction
        else None,
        "messages": [
            {
                "id": m.id,
                "sender": m.sender,
                "channel": m.channel,
                "tone": m.tone,
                "subject": m.subject,
                "content": m.content,
                "cta": m.cta,
                "status": m.status,
                "timestamp": m.timestamp.isoformat(),
            }
            for m in messages
        ],
        "notes": [
            {
                "id": i.id,
                "interaction_type": i.interaction_type,
                "title": i.title,
                "content": i.content,
                "created_at": i.created_at.isoformat(),
            }
            for i in interactions
        ],
        "activities": [
            {
                "id": a.id,
                "title": a.title,
                "channel": a.channel,
                "due_date": a.due_date.isoformat(),
                "status": a.status,
                "requires_approval": a.requires_approval,
                "customer_responded": a.customer_responded,
            }
            for a in activities
        ],
        "pipeline_history": [
            {
                "id": ph.id,
                "from_stage": ph.from_stage,
                "to_stage": ph.to_stage,
                "deal_value": ph.deal_value,
                "reason": ph.reason,
                "changed_at": ph.changed_at.isoformat(),
            }
            for ph in pipeline_history
        ],
        "timeline": timeline,
    }
