import json
import re
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from app.services.llm_service import llm_service
from models import BusinessKnowledge, Lead


CHANNEL_LABELS = {
    "cold_email": "Cold Email",
    "follow_up_email": "Follow-up Email",
    "linkedin": "LinkedIn Message",
    "whatsapp": "WhatsApp Message",
    "meeting_request": "Meeting Request",
    "product_intro": "Product Introduction",
    "service_recommendation": "Service Recommendation",
    "re_engagement": "Re-engagement Message",
    "sales_proposal": "Sales Proposal",
}

LENGTH_GUIDANCE = {
    "short": "Keep it concise (50-80 words, 2-3 punchy sentences).",
    "medium": "Keep it balanced (100-150 words, 2 short paragraphs + clear CTA).",
    "detailed": "Write a thorough message (180-250 words) addressing value, pain points, and next steps.",
}


class AIGenerator:
    """Smart multi-channel sales communication engine backed by configurable Groq LLM
    with grounded fallback templates when external AI APIs are unavailable."""

    def __init__(self, db: Session):
        self.db = db

    def _build_context(self, lead: Lead, bk: Optional[BusinessKnowledge]) -> Dict[str, str]:
        return {
            "lead_name": lead.name,
            "job_title": lead.job_title or "Decision Maker",
            "company": lead.company or "your team",
            "company_size": str(lead.company_size) if lead.company_size is not None else "Not specified",
            "industry": lead.industry or (bk.niche if bk and bk.niche else "your industry"),
            "requirements": lead.business_requirements or "Not specified",
            "score": f"{lead.score}/100 ({lead.status})",
            "stage": lead.pipeline_stage,
            "company_name": bk.company_name if bk and bk.company_name else "Our Sales Team",
            "niche": bk.niche if bk and bk.niche else "B2B Sales Solutions",
            "services": bk.services if bk and bk.services else "Configured in Business Profile",
            "pricing": bk.pricing_plans if bk and bk.pricing_plans else "Custom pricing upon consultation",
            "value_prop": bk.value_proposition if bk and bk.value_proposition else "",
            "objections": bk.objections if bk and bk.objections else "",
        }

    def _fallback_variations(
        self,
        ctx: Dict[str, str],
        channel: str,
        tone: str,
        length: str,
        variations: int,
    ) -> List[Dict[str, Any]]:
        ch_label = CHANNEL_LABELS.get(channel, channel)
        pain_points = [
            f"Streamlining operations for a {ctx['job_title']} at {ctx['company']}",
            f"Improving efficiency and ROI within {ctx['industry']}",
        ]
        results = []
        openers = [
            f"Hi {ctx['lead_name']},",
            f"Hello {ctx['lead_name']},",
            f"Dear {ctx['lead_name']},",
        ]
        ctas = [
            "Would you be open to a quick 10-minute call this week?",
            "Can I share a brief tailored breakdown for your team?",
            "Are you available Thursday or Friday for a short intro chat?",
        ]
        for idx in range(variations):
            opener = openers[idx % len(openers)]
            cta = ctas[idx % len(ctas)]
            subject = f"{ch_label}: Supporting {ctx['company']} ({ctx['niche']})"
            if channel in ("whatsapp", "linkedin"):
                subject = None
            body_parts = [
                opener,
                f"I noticed your role as {ctx['job_title']} at {ctx['company']}. At {ctx['company_name']}, we specialize in {ctx['niche']} — specifically {ctx['services']}.",
            ]
            if length in ("medium", "detailed"):
                body_parts.append(
                    f"Our transparent options ({ctx['pricing']}) are built to help teams like yours save time and improve results without hidden overhead."
                )
            if length == "detailed" and ctx["value_prop"]:
                body_parts.append(ctx["value_prop"])
            body_parts.append(cta)
            body_parts.append(f"Best regards,\n{ctx['company_name']}")
            results.append(
                {
                    "variation": idx + 1,
                    "subject": subject,
                    "body": "\n\n".join(body_parts),
                    "cta": cta,
                    "pain_points": pain_points,
                    "mode": "template_fallback",
                }
            )
        return results

    def generate_outreach(
        self,
        lead_id: int,
        channel: str = "cold_email",
        tone: str = "professional",
        length: str = "medium",
        variations: int = 2,
        custom_instructions: Optional[str] = None,
    ) -> Dict[str, Any]:
        lead = self.db.query(Lead).filter(Lead.id == lead_id).first()
        if not lead:
            return {"error": "Lead not found", "variations": []}

        bk = self.db.query(BusinessKnowledge).first()
        ctx = self._build_context(lead, bk)

        if not llm_service.is_configured:
            return {
                "lead_id": lead.id,
                "lead_name": lead.name,
                "channel": channel,
                "tone": tone,
                "length": length,
                "model": "template_fallback",
                "ai_available": False,
                "variations": self._fallback_variations(ctx, channel, tone, length, variations),
            }

        ch_label = CHANNEL_LABELS.get(channel, channel)
        length_rule = LENGTH_GUIDANCE.get(length, LENGTH_GUIDANCE["medium"])
        extra = f"\nAdditional instructions: {custom_instructions}" if custom_instructions else ""

        prompt = f"""Generate {variations} distinct, personalized {ch_label} variation(s) for the following CRM lead.
Strictly use ONLY the verified business information and lead details below. Never invent pricing, discounts, or fake case studies.

BUSINESS KNOWLEDGE:
- Company: {ctx['company_name']}
- Niche: {ctx['niche']}
- Services: {ctx['services']}
- Pricing: {ctx['pricing']}
- Value Proposition: {ctx['value_prop'] or 'Not specified'}
- Common Objection Handling: {ctx['objections'] or 'Not specified'}

LEAD PROFILE:
- Name: {ctx['lead_name']}
- Job Title: {ctx['job_title']}
- Company: {ctx['company']}
- Company/Fleet Size: {ctx['company_size']}
- Industry: {ctx['industry']}
- Requirements: {ctx['requirements']}
- Lead Score: {ctx['score']} | Pipeline Stage: {ctx['stage']}

STYLE REQUIREMENTS:
- Channel: {ch_label}
- Tone: {tone}
- Length: {length_rule}{extra}

Respond ONLY with valid JSON matching this exact structure:
{{
  "variations": [
    {{
      "variation": 1,
      "subject": "Subject line (or null for LinkedIn/WhatsApp)",
      "body": "Full personalized message body",
      "cta": "Clear call-to-action line",
      "pain_points": ["Pain point 1", "Pain point 2"]
    }}
  ]
}}"""

        res = llm_service.chat(
            [
                {
                    "role": "system",
                    "content": "You are an expert B2B sales copywriter. Output strictly valid JSON with no markdown code fences.",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.6,
            max_tokens=1400,
        )

        if res["ok"] and res["content"]:
            raw = res["content"]
            match = re.search(r"\{.*\}", raw, re.DOTALL)
            if match:
                try:
                    parsed = json.loads(match.group(0))
                    var_list = parsed.get("variations", [])
                    if isinstance(var_list, list) and var_list:
                        for i, item in enumerate(var_list):
                            item["variation"] = i + 1
                            item["mode"] = "groq_llm"
                        return {
                            "lead_id": lead.id,
                            "lead_name": lead.name,
                            "channel": channel,
                            "tone": tone,
                            "length": length,
                            "model": res["model"],
                            "ai_available": True,
                            "variations": var_list,
                        }
                except json.JSONDecodeError:
                    pass
            # If LLM returned plain text instead of JSON, wrap it cleanly
            return {
                "lead_id": lead.id,
                "lead_name": lead.name,
                "channel": channel,
                "tone": tone,
                "length": length,
                "model": res["model"],
                "ai_available": True,
                "variations": [
                    {
                        "variation": 1,
                        "subject": f"{ch_label} for {lead.name}" if channel not in ("whatsapp", "linkedin") else None,
                        "body": raw,
                        "cta": "Let me know if you'd like to connect briefly this week.",
                        "pain_points": [f"Tailored {ctx['niche']} value for {ctx['job_title']}"],
                        "mode": "groq_llm",
                    }
                ],
            }

        return {
            "lead_id": lead.id,
            "lead_name": lead.name,
            "channel": channel,
            "tone": tone,
            "length": length,
            "model": "template_fallback",
            "ai_available": False,
            "warning": res.get("error"),
            "variations": self._fallback_variations(ctx, channel, tone, length, variations),
        }

    def generate_sales_message(self, lead_id: int) -> str:
        """Backward-compatible legacy entry point used by legacy endpoints."""
        res = self.generate_outreach(
            lead_id=lead_id,
            channel="cold_email",
            tone="professional",
            length="short",
            variations=1,
        )
        if res.get("variations"):
            return res["variations"][0]["body"]
        return res.get("error") or "Error: Unable to generate sales message."
