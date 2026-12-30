from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user, log_audit, require_admin
from database import get_db
from models import Lead, LeadScore, Rule, User
from rules_engine import SalesRuleEngine
from schemas import RuleCreate, RuleOut, RuleUpdate, ScoreDetailOut

router = APIRouter(prefix="/api/scoring", tags=["Lead Scoring & Intelligence"])


@router.get("/rules", response_model=List[RuleOut])
def list_rules(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return [RuleOut.model_validate(r) for r in db.query(Rule).order_by(Rule.id.asc()).all()]


@router.post("/rules", response_model=RuleOut, status_code=status.HTTP_201_CREATED)
def create_rule(
    request: Request,
    payload: RuleCreate,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    rule = Rule(
        name=payload.name or f"{payload.condition_field} {payload.operator} {payload.condition_value}",
        condition_field=payload.condition_field,
        operator=payload.operator,
        condition_value=payload.condition_value,
        score_change=payload.score_change,
        weight=payload.weight,
        explanation=payload.explanation,
        is_active=payload.is_active,
    )
    db.add(rule)
    db.commit()
    db.refresh(rule)
    log_audit(
        db,
        action="scoring.create_rule",
        resource_type="rule",
        resource_id=str(rule.id),
        user_id=admin.id,
        request=request,
    )
    return RuleOut.model_validate(rule)


@router.put("/rules/{rule_id}", response_model=RuleOut)
def update_rule(
    rule_id: int,
    payload: RuleUpdate,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    rule = db.query(Rule).filter(Rule.id == rule_id).first()
    if not rule:
        raise HTTPException(status_code=404, detail="Scoring rule not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(rule, k, v)
    db.commit()
    db.refresh(rule)
    return RuleOut.model_validate(rule)


@router.delete("/rules/{rule_id}")
def delete_rule(
    rule_id: int,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    rule = db.query(Rule).filter(Rule.id == rule_id).first()
    if not rule:
        raise HTTPException(status_code=404, detail="Scoring rule not found")
    db.delete(rule)
    db.commit()
    return {"status": "ok", "deleted_id": rule_id}


@router.post("/evaluate-all")
def evaluate_all_leads(
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    count = SalesRuleEngine(db).evaluate_all_leads()
    return {"status": "ok", "evaluated_count": count}


@router.post("/evaluate/{lead_id}", response_model=ScoreDetailOut)
def evaluate_single_lead(
    lead_id: int,
    include_ai_summary: bool = Query(False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    if current_user.role != "admin" and lead.assigned_to_id not in (None, current_user.id):
        raise HTTPException(status_code=403, detail="Not authorized to evaluate this lead")

    res = SalesRuleEngine(db).evaluate_lead(
        lead_id=lead_id,
        include_ai_summary=include_ai_summary,
        persist_history=True,
    )
    rec = res["score_record"]
    return ScoreDetailOut(
        lead_id=lead.id,
        lead_name=lead.name,
        total_score=rec.total_score,
        temperature=rec.temperature,
        qualification_status=rec.qualification_status,
        purchase_intent=rec.purchase_intent,
        customer_fit=rec.customer_fit,
        estimated_value=rec.estimated_value,
        priority=rec.priority,
        positive_factors=rec.positive_factors or [],
        negative_factors=rec.negative_factors or [],
        recommended_action=rec.recommended_action or "",
        ai_summary=rec.ai_summary,
        scoring_method=rec.scoring_method,
        evaluated_at=rec.evaluated_at,
    )


@router.get("/{lead_id}", response_model=ScoreDetailOut)
def get_lead_score_detail(
    lead_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    if current_user.role != "admin" and lead.assigned_to_id not in (None, current_user.id):
        raise HTTPException(status_code=403, detail="Not authorized to view this lead")

    rec = (
        db.query(LeadScore)
        .filter(LeadScore.lead_id == lead_id)
        .order_by(LeadScore.evaluated_at.desc())
        .first()
    )
    if not rec:
        res = SalesRuleEngine(db).evaluate_lead(lead_id=lead_id)
        rec = res["score_record"]

    return ScoreDetailOut(
        lead_id=lead.id,
        lead_name=lead.name,
        total_score=rec.total_score,
        temperature=rec.temperature,
        qualification_status=rec.qualification_status,
        purchase_intent=rec.purchase_intent,
        customer_fit=rec.customer_fit,
        estimated_value=rec.estimated_value,
        priority=rec.priority,
        positive_factors=rec.positive_factors or [],
        negative_factors=rec.negative_factors or [],
        recommended_action=rec.recommended_action or "",
        ai_summary=rec.ai_summary,
        scoring_method=rec.scoring_method,
        evaluated_at=rec.evaluated_at,
    )
