import os
from typing import Any, Dict, List, Optional, Tuple

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    brier_score_loss,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sqlalchemy.orm import Session

from app.core.config import settings
from models import Interaction, Lead, Message, MLModelRun, Prediction
from rules_engine import SalesRuleEngine

MIN_TOTAL_CLOSED = 20
MIN_PER_CLASS = 5

try:
    from xgboost import XGBClassifier

    HAS_XGBOOST = True
except ImportError:
    XGBClassifier = None
    HAS_XGBOOST = False


class PredictiveSalesService:
    """Real ML conversion prediction pipeline with strict data-readiness validation.

    NEVER trains on fabricated labels. Requires genuine historical Won/Lost deals.
    When sufficient historical labels are unavailable, clearly reports data-readiness
    requirements and uses the explainable rule engine as the operational fallback.
    """

    def __init__(self, db: Session):
        self.db = db

    @property
    def artifact_path(self) -> str:
        return os.path.join(settings.ml_models_dir, "conversion_model.joblib")

    def _extract_features_for_lead(self, lead: Lead) -> Dict[str, Any]:
        msg_count = self.db.query(Message).filter(Message.lead_id == lead.id).count()
        int_count = self.db.query(Interaction).filter(Interaction.lead_id == lead.id).count()
        title = (lead.job_title or "unknown").lower()
        if "owner" in title:
            title_bucket = "owner_operator"
        elif "fleet" in title:
            title_bucket = "fleet_manager"
        elif "ceo" in title or "founder" in title or "president" in title:
            title_bucket = "executive"
        elif "manager" in title or "director" in title:
            title_bucket = "manager"
        elif "driver" in title:
            title_bucket = "driver"
        else:
            title_bucket = "other"

        return {
            "score": float(lead.score or 0),
            "company_size": float(lead.company_size if lead.company_size is not None else 0),
            "deal_value": float(lead.deal_value or 0.0),
            "budget": float(lead.budget or 0.0),
            "has_email": 1.0 if lead.email else 0.0,
            "has_phone": 1.0 if lead.phone else 0.0,
            "has_company": 1.0 if lead.company else 0.0,
            "message_count": float(msg_count),
            "interaction_count": float(int_count),
            "title_bucket": title_bucket,
            "lead_source": (lead.lead_source or "unknown").lower(),
        }

    def get_data_readiness(self) -> Dict[str, Any]:
        won_count = self.db.query(Lead).filter(Lead.pipeline_stage == "Won").count()
        lost_count = self.db.query(Lead).filter(Lead.pipeline_stage == "Lost").count()
        total_closed = won_count + lost_count
        total_leads = self.db.query(Lead).count()

        ready = (
            total_closed >= MIN_TOTAL_CLOSED
            and won_count >= MIN_PER_CLASS
            and lost_count >= MIN_PER_CLASS
        )

        active_run = (
            self.db.query(MLModelRun)
            .filter(MLModelRun.is_active == True)  # noqa: E712
            .order_by(MLModelRun.trained_at.desc())
            .first()
        )
        all_runs = self.db.query(MLModelRun).order_by(MLModelRun.trained_at.desc()).limit(10).all()

        return {
            "is_ready_for_ml": ready,
            "has_trained_model": bool(active_run and os.path.exists(self.artifact_path)),
            "xgboost_available": HAS_XGBOOST,
            "counts": {
                "total_leads": total_leads,
                "won_deals": won_count,
                "lost_deals": lost_count,
                "total_closed": total_closed,
            },
            "requirements": {
                "min_total_closed": MIN_TOTAL_CLOSED,
                "min_won": MIN_PER_CLASS,
                "min_lost": MIN_PER_CLASS,
            },
            "message": (
                "Sufficient real historical Won/Lost outcomes available for ML training."
                if ready
                else (
                    f"Insufficient historical outcomes for validated ML training "
                    f"(have {won_count} Won and {lost_count} Lost; need at least {MIN_PER_CLASS} Won, "
                    f"{MIN_PER_CLASS} Lost, and {MIN_TOTAL_CLOSED} total closed deals). "
                    "Operating with the transparent rule-based scoring engine until sufficient real deal outcomes accumulate."
                )
            ),
            "active_model": {
                "model_name": active_run.model_name,
                "sample_count": active_run.sample_count,
                "accuracy": active_run.accuracy,
                "precision": active_run.precision,
                "recall": active_run.recall,
                "f1_score": active_run.f1_score,
                "roc_auc": active_run.roc_auc,
                "brier_score": active_run.brier_score,
                "feature_importances": active_run.feature_importances,
                "trained_at": active_run.trained_at.isoformat(),
            }
            if active_run
            else None,
            "model_runs": [
                {
                    "id": r.id,
                    "model_name": r.model_name,
                    "sample_count": r.sample_count,
                    "accuracy": r.accuracy,
                    "precision": r.precision,
                    "recall": r.recall,
                    "f1_score": r.f1_score,
                    "roc_auc": r.roc_auc,
                    "brier_score": r.brier_score,
                    "is_active": r.is_active,
                    "trained_at": r.trained_at.isoformat(),
                }
                for r in all_runs
            ],
        }

    def train_and_evaluate(self) -> Dict[str, Any]:
        readiness = self.get_data_readiness()
        if not readiness["is_ready_for_ml"]:
            return {
                "trained": False,
                "reason": readiness["message"],
                "data_readiness": readiness,
            }

        closed_leads = (
            self.db.query(Lead)
            .filter(Lead.pipeline_stage.in_(["Won", "Lost"]))
            .all()
        )
        rows = [self._extract_features_for_lead(l) for l in closed_leads]
        y = np.array([1 if l.pipeline_stage == "Won" else 0 for l in closed_leads])
        X = pd.DataFrame(rows)

        num_cols = [
            "score",
            "company_size",
            "deal_value",
            "budget",
            "has_email",
            "has_phone",
            "has_company",
            "message_count",
            "interaction_count",
        ]
        cat_cols = ["title_bucket", "lead_source"]

        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.25, random_state=42, stratify=y
        )

        candidates: List[Tuple[str, Any]] = [
            ("LogisticRegression", LogisticRegression(max_iter=500, class_weight="balanced")),
            ("RandomForest", RandomForestClassifier(n_estimators=120, random_state=42, class_weight="balanced")),
        ]
        if HAS_XGBOOST and XGBClassifier is not None:
            candidates.append(
                (
                    "XGBoost",
                    XGBClassifier(
                        n_estimators=100,
                        max_depth=4,
                        learning_rate=0.08,
                        eval_metric="logloss",
                        random_state=42,
                    ),
                )
            )
        else:
            candidates.append(
                ("GradientBoosting", GradientBoostingClassifier(n_estimators=100, random_state=42))
            )

        best_auc = -1.0
        best_model_name = None
        best_pipeline = None
        best_run_obj = None
        evaluation_results = []

        # Deactivate previous runs
        self.db.query(MLModelRun).update({"is_active": False})

        for name, clf in candidates:
            preprocessor = ColumnTransformer(
                transformers=[
                    ("num", StandardScaler(), num_cols),
                    ("cat", OneHotEncoder(handle_unknown="ignore"), cat_cols),
                ]
            )
            pipe = Pipeline([("prep", preprocessor), ("clf", clf)])
            pipe.fit(X_train, y_train)

            y_pred = pipe.predict(X_test)
            y_prob = pipe.predict_proba(X_test)[:, 1]

            acc = float(accuracy_score(y_test, y_pred))
            prec = float(precision_score(y_test, y_pred, zero_division=0))
            rec = float(recall_score(y_test, y_pred, zero_division=0))
            f1 = float(f1_score(y_test, y_pred, zero_division=0))
            try:
                auc = float(roc_auc_score(y_test, y_prob))
            except ValueError:
                auc = 0.5
            brier = float(brier_score_loss(y_test, y_prob))

            # Extract top feature importances
            feat_names = num_cols + list(
                pipe.named_steps["prep"].named_transformers_["cat"].get_feature_names_out(cat_cols)
            )
            importances = []
            fitted_clf = pipe.named_steps["clf"]
            if hasattr(fitted_clf, "feature_importances_"):
                raw_imp = fitted_clf.feature_importances_
            elif hasattr(fitted_clf, "coef_"):
                raw_imp = np.abs(fitted_clf.coef_[0])
            else:
                raw_imp = np.zeros(len(feat_names))

            for fname, imp in sorted(zip(feat_names, raw_imp), key=lambda x: x[1], reverse=True)[:8]:
                importances.append({"feature": str(fname), "importance": round(float(imp), 4)})

            run = MLModelRun(
                model_name=name,
                sample_count=len(closed_leads),
                positive_count=int(y.sum()),
                negative_count=int(len(y) - y.sum()),
                accuracy=round(acc, 4),
                precision=round(prec, 4),
                recall=round(rec, 4),
                f1_score=round(f1, 4),
                roc_auc=round(auc, 4),
                brier_score=round(brier, 4),
                feature_importances=importances,
                is_active=False,
                artifact_path=self.artifact_path,
            )
            self.db.add(run)
            self.db.flush()

            evaluation_results.append(
                {
                    "model_name": name,
                    "accuracy": round(acc, 4),
                    "precision": round(prec, 4),
                    "recall": round(rec, 4),
                    "f1_score": round(f1, 4),
                    "roc_auc": round(auc, 4),
                    "brier_score": round(brier, 4),
                    "feature_importances": importances,
                }
            )

            rank_metric = auc if auc > 0 else f1
            if rank_metric > best_auc:
                best_auc = rank_metric
                best_model_name = name
                best_pipeline = pipe
                best_run_obj = run

        if best_pipeline is not None and best_run_obj is not None:
            joblib.dump(
                {
                    "pipeline": best_pipeline,
                    "model_name": best_model_name,
                    "brier_score": best_run_obj.brier_score,
                    "feature_importances": best_run_obj.feature_importances,
                },
                self.artifact_path,
            )
            best_run_obj.is_active = True

        self.db.commit()
        return {
            "trained": True,
            "best_model": best_model_name,
            "sample_count": len(closed_leads),
            "evaluations": evaluation_results,
        }

    def predict_lead(self, lead_id: int) -> Dict[str, Any]:
        lead = self.db.query(Lead).filter(Lead.id == lead_id).first()
        if not lead:
            return {"error": "Lead not found"}

        active_run = (
            self.db.query(MLModelRun)
            .filter(MLModelRun.is_active == True)  # noqa: E712
            .order_by(MLModelRun.trained_at.desc())
            .first()
        )

        # If a genuinely trained ML model artifact exists, use it
        if active_run and os.path.exists(self.artifact_path):
            bundle = joblib.load(self.artifact_path)
            pipe = bundle["pipeline"]
            feats = self._extract_features_for_lead(lead)
            X_one = pd.DataFrame([feats])
            prob = float(pipe.predict_proba(X_one)[0, 1])
            brier = bundle.get("brier_score")
            if brier is not None and brier <= 0.15:
                confidence = "High (Well-Calibrated ML)"
            elif brier is not None and brier <= 0.25:
                confidence = "Moderate (Calibrated ML)"
            else:
                confidence = "Low (Early ML Sample)"

            action = (
                "Prioritize immediate sales engagement — high ML conversion likelihood."
                if prob >= 0.65
                else (
                    "Continue targeted nurturing and qualification."
                    if prob >= 0.35
                    else "Deprioritize active calling; monitor for stronger intent signals."
                )
            )
            pred = Prediction(
                lead_id=lead.id,
                model_name=bundle["model_name"],
                model_version=f"run-{active_run.id}",
                conversion_probability=round(prob, 4),
                confidence_level=confidence,
                calibration_score=brier,
                contributing_features=bundle.get("feature_importances", [])[:5],
                recommended_action=action,
                is_fallback_rule_based=False,
            )
            self.db.add(pred)
            self.db.commit()
            self.db.refresh(pred)
            return self._prediction_to_dict(pred, lead)

        # Otherwise transparently fall back to explainable rules engine (NEVER pretend it's trained ML)
        eval_res = SalesRuleEngine(self.db).evaluate_lead(lead.id, include_ai_summary=False, persist_history=False)
        score = eval_res["total_score"]
        rule_prob = round(min(0.95, max(0.05, score / 100.0)), 4)
        factors = [
            {"feature": f["rule_name"], "importance": f["points"]}
            for f in (eval_res["positive_factors"] + eval_res["negative_factors"])[:5]
        ]

        pred = Prediction(
            lead_id=lead.id,
            model_name="ExplainableRulesFallback",
            model_version="rules-v2",
            conversion_probability=rule_prob,
            confidence_level="Data-Dependent (Rules Engine Fallback — Train ML once 20+ Won/Lost deals exist)",
            calibration_score=None,
            contributing_features=factors,
            recommended_action=eval_res["recommended_action"],
            is_fallback_rule_based=True,
        )
        self.db.add(pred)
        self.db.commit()
        self.db.refresh(pred)
        return self._prediction_to_dict(pred, lead)

    @staticmethod
    def _prediction_to_dict(pred: Prediction, lead: Lead) -> Dict[str, Any]:
        return {
            "id": pred.id,
            "lead_id": pred.lead_id,
            "lead_name": lead.name,
            "model_name": pred.model_name,
            "model_version": pred.model_version,
            "conversion_probability": pred.conversion_probability,
            "conversion_percentage": round(pred.conversion_probability * 100, 1),
            "confidence_level": pred.confidence_level,
            "calibration_score": pred.calibration_score,
            "contributing_features": pred.contributing_features or [],
            "recommended_action": pred.recommended_action,
            "is_fallback_rule_based": pred.is_fallback_rule_based,
            "predicted_at": pred.predicted_at.isoformat(),
        }
