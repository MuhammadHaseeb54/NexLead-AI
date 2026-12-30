from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy.orm import Session

from app.services.llm_service import llm_service
from models import Interaction, Lead, LeadScore, Rule


class SalesRuleEngine:
    """Explainable, weighted, multi-operator lead scoring engine.

    Preserves backward compatibility with legacy evaluate_lead(lead_id) callers while
    producing transparent positive/negative factors, intent, fit, value, priority,
    recommended actions, and persisted LeadScore audit records.
    """

    def __init__(self, db: Session):
        self.db = db

    @staticmethod
    def _match_rule(lead: Lead, rule: Rule) -> bool:
        val = getattr(lead, rule.condition_field, None)
        op = (rule.operator or "equals").lower()
        target = str(rule.condition_value or "").strip()

        if op == "not_empty":
            return val is not None and str(val).strip() != ""

        if val is None or str(val).strip() == "":
            return False

        val_str = str(val).strip().lower()
        target_lower = target.lower()

        if op == "equals":
            return val_str == target_lower
        if op == "contains":
            return target_lower in val_str
        if op == "in":
            choices = [c.strip().lower() for c in target.split(",") if c.strip()]
            return val_str in choices

        # Numeric comparisons
        try:
            num_val = float(val)
            num_target = float(target)
        except (ValueError, TypeError):
            return False

        if op == "gte":
            return num_val >= num_target
        if op == "lte":
            return num_val <= num_target
        if op == "gt":
            return num_val > num_target
        if op == "lt":
            return num_val < num_target
        return False

    @staticmethod
    def _classify_lead(
        lead: Lead,
        score: int,
        positive_factors: List[Dict[str, Any]],
        negative_factors: List[Dict[str, Any]],
    ) -> Tuple[str, str, str, str, float, str, str]:
        if score >= 70:
            temperature = "Hot"
            qualification = "Sales Qualified"
            intent = "High"
            priority = "Critical" if score >= 85 else "High"
        elif score >= 40:
            temperature = "Warm"
            qualification = "Marketing Qualified"
            intent = "Medium"
            priority = "Medium"
        else:
            temperature = "Cold"
            qualification = "Needs Nurturing" if score >= 20 else "Unqualified"
            intent = "Low"
            priority = "Low"

        # Customer fit based on positive vs negative signal balance
        pos_pts = sum(f["points"] for f in positive_factors)
        neg_pts = abs(sum(f["points"] for f in negative_factors))
        if pos_pts >= 60 and neg_pts == 0:
            fit = "Strong Fit"
        elif pos_pts >= 30:
            fit = "Moderate Fit"
        else:
            fit = "Low Fit"

        # Business value estimation from real lead attributes (never fabricated)
        if lead.deal_value and lead.deal_value > 0:
            est_value = float(lead.deal_value)
        elif lead.budget and lead.budget > 0:
            est_value = float(lead.budget)
        elif lead.company_size and lead.company_size > 0:
            est_value = float(lead.company_size * 450)
        else:
            est_value = 0.0

        # Recommended next action
        if lead.opted_out:
            action = "Do not contact — lead has opted out of outreach."
        elif temperature == "Hot":
            action = "Schedule discovery call within 24 hours and send personalized outreach."
        elif temperature == "Warm":
            action = "Enroll in 7-day nurture sequence and share relevant case study or pricing tiers."
        else:
            if not lead.company_size or not lead.phone:
                action = "Enrich missing firmographic data (company size, phone, budget) before active outreach."
            else:
                action = "Keep in passive nurture list and re-evaluate when engagement signals increase."

        return temperature, qualification, intent, fit, est_value, priority, action

    def generate_ai_summary(self, lead: Lead, score_data: Dict[str, Any]) -> str:
        fallback = (
            f"{lead.name} ({lead.job_title or 'Unknown role'}"
            f"{' at ' + lead.company if lead.company else ''}) scored {score_data['total_score']}/100 "
            f"({score_data['temperature']} / {score_data['qualification_status']}). "
            f"Next step: {score_data['recommended_action']}"
        )
        if not llm_service.is_configured:
            return fallback

        prompt = (
            "Write a concise 2-sentence factual sales intelligence summary for this CRM lead. "
            "Do NOT invent any attributes not explicitly provided.\n"
            f"Lead: {lead.name} | Title: {lead.job_title or 'N/A'} | Company: {lead.company or 'N/A'} "
            f"| Size: {lead.company_size if lead.company_size is not None else 'N/A'} "
            f"| Industry: {lead.industry or 'N/A'} | Stage: {lead.pipeline_stage}\n"
            f"Score: {score_data['total_score']}/100 ({score_data['temperature']})\n"
            f"Positive signals: {[f['explanation'] for f in score_data['positive_factors']]}\n"
            f"Negative signals: {[f['explanation'] for f in score_data['negative_factors']]}"
        )
        res = llm_service.chat(
            [
                {"role": "system", "content": "You are a factual CRM analyst. Never fabricate data."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.2,
            max_tokens=160,
        )
        return res["content"] if res["ok"] and res["content"] else fallback

    def evaluate_lead(
        self,
        lead_id: int,
        include_ai_summary: bool = False,
        persist_history: bool = True,
    ) -> Optional[Dict[str, Any]]:
        lead = self.db.query(Lead).filter(Lead.id == lead_id).first()
        if not lead:
            return None

        rules = self.db.query(Rule).filter(Rule.is_active == True).all()  # noqa: E712
        raw_score = 0.0
        positive_factors: List[Dict[str, Any]] = []
        negative_factors: List[Dict[str, Any]] = []
        reasoning: List[str] = []

        for rule in rules:
            if self._match_rule(lead, rule):
                weighted_pts = round(rule.score_change * (rule.weight or 1.0))
                raw_score += weighted_pts
                factor = {
                    "rule_id": rule.id,
                    "rule_name": rule.name or f"{rule.condition_field} {rule.operator} {rule.condition_value}",
                    "field": rule.condition_field,
                    "operator": rule.operator,
                    "points": weighted_pts,
                    "explanation": rule.explanation,
                }
                if weighted_pts >= 0:
                    positive_factors.append(factor)
                else:
                    negative_factors.append(factor)
                reasoning.append(f"{rule.explanation} ({'+' if weighted_pts >= 0 else ''}{weighted_pts} pts)")

        # Penalize missing contact essentials transparently
        if not lead.email:
            negative_factors.append(
                {
                    "rule_id": None,
                    "rule_name": "Missing Email",
                    "field": "email",
                    "operator": "missing",
                    "points": -10,
                    "explanation": "Missing email address limits automated outreach reachability.",
                }
            )
            raw_score -= 10
            reasoning.append("Missing email address (-10 pts)")

        if lead.opted_out:
            negative_factors.append(
                {
                    "rule_id": None,
                    "rule_name": "Opted Out",
                    "field": "opted_out",
                    "operator": "equals",
                    "points": -50,
                    "explanation": "Lead opted out of sales communications.",
                }
            )
            raw_score -= 50
            reasoning.append("Lead opted out (-50 pts)")

        clamped_score = max(0, min(100, int(round(raw_score))))
        (
            temperature,
            qualification,
            intent,
            fit,
            est_value,
            priority,
            action,
        ) = self._classify_lead(lead, clamped_score, positive_factors, negative_factors)

        score_data = {
            "total_score": clamped_score,
            "temperature": temperature,
            "qualification_status": qualification,
            "purchase_intent": intent,
            "customer_fit": fit,
            "estimated_value": est_value,
            "priority": priority,
            "positive_factors": positive_factors,
            "negative_factors": negative_factors,
            "recommended_action": action,
        }

        ai_summary = (
            self.generate_ai_summary(lead, score_data)
            if include_ai_summary
            else (
                lead.ai_summary
                or f"{lead.name} ({lead.job_title or 'N/A'}) scored {clamped_score}/100 ({temperature}). {action}"
            )
        )

        # Update Lead record
        lead.score = clamped_score
        lead.status = temperature
        lead.qualification_status = qualification
        lead.purchase_intent = intent
        lead.priority = priority
        lead.recommended_action = action
        lead.ai_summary = ai_summary

        score_record = None
        if persist_history:
            score_record = LeadScore(
                lead_id=lead.id,
                total_score=clamped_score,
                temperature=temperature,
                qualification_status=qualification,
                purchase_intent=intent,
                customer_fit=fit,
                estimated_value=est_value,
                priority=priority,
                positive_factors=positive_factors,
                negative_factors=negative_factors,
                recommended_action=action,
                ai_summary=ai_summary,
                scoring_method="rules",
            )
            self.db.add(score_record)

        self.db.commit()
        self.db.refresh(lead)
        if score_record:
            self.db.refresh(score_record)

        return {
            "lead": lead,
            "reasoning": reasoning,
            "score_record": score_record,
            **score_data,
            "ai_summary": ai_summary,
        }

    def evaluate_all_leads(self) -> int:
        leads = self.db.query(Lead).all()
        for l in leads:
            self.evaluate_lead(l.id, include_ai_summary=False, persist_history=True)
        return len(leads)
