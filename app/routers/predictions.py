from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import get_current_user, require_admin
from app.services.ml_service import PredictiveSalesService
from database import get_db
from models import Lead, Prediction, User

router = APIRouter(prefix="/api/predictions", tags=["Predictive Sales ML"])


@router.get("/status")
def get_ml_readiness_status(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return PredictiveSalesService(db).get_data_readiness()


@router.post("/train")
def train_conversion_models(
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return PredictiveSalesService(db).train_and_evaluate()


@router.post("/lead/{lead_id}")
def predict_single_lead(
    lead_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    if current_user.role != "admin" and lead.assigned_to_id not in (None, current_user.id):
        raise HTTPException(status_code=403, detail="Not authorized to predict for this lead")
    return PredictiveSalesService(db).predict_lead(lead_id)


@router.get("/history")
def list_prediction_history(
    lead_id: int = None,
    limit: int = 50,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Prediction).join(Lead, Prediction.lead_id == Lead.id)
    if lead_id is not None:
        q = q.filter(Prediction.lead_id == lead_id)
    if current_user.role != "admin":
        q = q.filter((Lead.assigned_to_id == current_user.id) | (Lead.assigned_to_id.is_(None)))
    items = q.order_by(Prediction.predicted_at.desc()).limit(min(limit, 200)).all()
    return [
        {
            "id": p.id,
            "lead_id": p.lead_id,
            "lead_name": p.lead.name if p.lead else None,
            "model_name": p.model_name,
            "model_version": p.model_version,
            "conversion_probability": p.conversion_probability,
            "conversion_percentage": round(p.conversion_probability * 100, 1),
            "confidence_level": p.confidence_level,
            "calibration_score": p.calibration_score,
            "contributing_features": p.contributing_features or [],
            "recommended_action": p.recommended_action,
            "is_fallback_rule_based": p.is_fallback_rule_based,
            "predicted_at": p.predicted_at.isoformat(),
        }
        for p in items
    ]
