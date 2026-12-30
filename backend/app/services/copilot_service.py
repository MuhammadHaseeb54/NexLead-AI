import re
from typing import Any, Dict, List, Optional
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ai_generator import AIGenerator
from app.services.llm_service import llm_service
from app.services.rag_service import RAGService
from models import (
    BusinessKnowledge,
    Campaign,
    CopilotConversation,
    CopilotMessage,
    Lead,
    LeadScore,
    User,
)
from rules_engine import SalesRuleEngine


class SalesCopilotService:
    """Conversational AI Sales Copilot with controlled, RBAC-checked CRM tool execution.

    Never executes arbitrary SQL. All CRM queries pass through explicit Python tool functions
    scoped to the authenticated user's permissions.
    """

    def __init__(self, db: Session, user: User):
        self.db = db
        self.user = user

    def _scoped_leads(self):
        q = self.db.query(Lead)
        if self.user.role != "admin":
            q = q.filter(or_(Lead.assigned_to_id == self.user.id, Lead.assigned_to_id.is_(None)))
        return q

    # --------------------------------------------------------
    # Controlled CRM Tool Registry
    # --------------------------------------------------------
    def tool_top_priority_leads(self, limit: int = 5) -> Dict[str, Any]:
        leads = (
            self._scoped_leads()
            .filter(Lead.pipeline_stage.notin_(["Won", "Lost"]), Lead.opted_out == False)  # noqa: E712
            .order_by(Lead.score.desc(), Lead.deal_value.desc())
            .limit(limit)
            .all()
        )
        return {
            "tool": "get_top_priority_leads",
            "count": len(leads),
            "leads": [
                {
                    "id": l.id,
                    "name": l.name,
                    "job_title": l.job_title,
                    "company": l.company,
                    "score": l.score,
                    "status": l.status,
                    "priority": l.priority,
                    "stage": l.pipeline_stage,
                    "deal_value": l.deal_value,
                    "recommended_action": l.recommended_action,
                }
                for l in leads
            ],
        }

    def tool_lookup_lead(self, query_text: str, lead_id: Optional[int] = None) -> Dict[str, Any]:
        lead = None
        if lead_id:
            lead = self._scoped_leads().filter(Lead.id == lead_id).first()
        if not lead:
            # Try matching any lead name mentioned in the user message
            all_leads = self._scoped_leads().limit(300).all()
            lower_q = query_text.lower()
            for l in all_leads:
                if l.name and l.name.lower() in lower_q:
                    lead = l
                    break
                if l.email and l.email.lower() in lower_q:
                    lead = l
                    break
        if not lead:
            return {"tool": "lookup_lead", "found": False}

        score_rec = (
            self.db.query(LeadScore)
            .filter(LeadScore.lead_id == lead.id)
            .order_by(LeadScore.evaluated_at.desc())
            .first()
        )
        if not score_rec:
            res = SalesRuleEngine(self.db).evaluate_lead(lead.id)
            score_rec = res["score_record"]

        return {
            "tool": "lookup_lead",
            "found": True,
            "lead": {
                "id": lead.id,
                "name": lead.name,
                "email": lead.email,
                "phone": lead.phone,
                "company": lead.company,
                "job_title": lead.job_title,
                "company_size": lead.company_size,
                "industry": lead.industry,
                "score": lead.score,
                "temperature": lead.status,
                "qualification_status": lead.qualification_status,
                "purchase_intent": lead.purchase_intent,
                "priority": lead.priority,
                "pipeline_stage": lead.pipeline_stage,
                "deal_value": lead.deal_value,
                "recommended_action": lead.recommended_action,
                "positive_factors": score_rec.positive_factors if score_rec else [],
                "negative_factors": score_rec.negative_factors if score_rec else [],
            },
        }

    def tool_analytics_summary(self) -> Dict[str, Any]:
        leads = self._scoped_leads().all()
        total = len(leads)
        hot = sum(1 for l in leads if l.status == "Hot")
        warm = sum(1 for l in leads if l.status == "Warm")
        cold = sum(1 for l in leads if l.status == "Cold")
        won = sum(1 for l in leads if l.pipeline_stage == "Won")
        lost = sum(1 for l in leads if l.pipeline_stage == "Lost")
        pipeline_val = sum(float(l.deal_value or 0) for l in leads if l.pipeline_stage != "Lost")
        avg_score = round(sum(l.score for l in leads) / total, 1) if total else 0.0
        campaigns = self.db.query(Campaign).all()
        return {
            "tool": "get_analytics_summary",
            "total_leads": total,
            "hot_leads": hot,
            "warm_leads": warm,
            "cold_leads": cold,
            "won_deals": won,
            "lost_deals": lost,
            "conversion_rate": round((won / total) * 100, 1) if total else 0.0,
            "pipeline_value": round(pipeline_val, 2),
            "average_score": avg_score,
            "campaigns": [{"name": c.name, "status": c.status, "channel": c.channel} for c in campaigns],
        }

    def tool_search_leads(self, query_text: str) -> Dict[str, Any]:
        q = self._scoped_leads()
        lower = query_text.lower()
        if "hot" in lower:
            q = q.filter(Lead.status == "Hot")
        elif "warm" in lower:
            q = q.filter(Lead.status == "Warm")
        elif "cold" in lower:
            q = q.filter(Lead.status == "Cold")

        for title_kw in ("owner operator", "fleet manager", "ceo", "dispatcher", "manager", "driver"):
            if title_kw in lower:
                q = q.filter(Lead.job_title.ilike(f"%{title_kw}%"))
                break

        leads = q.order_by(Lead.score.desc()).limit(10).all()
        return {
            "tool": "search_leads",
            "count": len(leads),
            "leads": [
                {
                    "id": l.id,
                    "name": l.name,
                    "job_title": l.job_title,
                    "company": l.company,
                    "score": l.score,
                    "status": l.status,
                    "stage": l.pipeline_stage,
                }
                for l in leads
            ],
        }

    def _run_tools_for_message(
        self, message: str, explicit_lead_id: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        lower = message.lower()
        executed: List[Dict[str, Any]] = []

        # 1. Specific lead lookup
        if explicit_lead_id or any(
            kw in lower for kw in ("why is", "summarize", "profile", "about", "email", "draft", "strategy", "pain point", "score")
        ):
            lead_res = self.tool_lookup_lead(message, lead_id=explicit_lead_id)
            if lead_res.get("found"):
                executed.append(lead_res)
                if any(kw in lower for kw in ("generate", "write", "draft", "email", "message")):
                    gen = AIGenerator(self.db).generate_outreach(
                        lead_id=lead_res["lead"]["id"],
                        channel="cold_email",
                        tone="professional",
                        length="medium",
                        variations=1,
                    )
                    if gen.get("variations"):
                        executed.append(
                            {
                                "tool": "draft_outreach",
                                "lead_id": lead_res["lead"]["id"],
                                "draft": gen["variations"][0],
                            }
                        )

        # 2. Priority / contact today
        if any(kw in lower for kw in ("today", "priority", "highest", "top lead", "contact", "call first", "best lead")):
            executed.append(self.tool_top_priority_leads(limit=5))

        # 3. Search / matching leads
        if any(kw in lower for kw in ("find", "show", "list", "matching", "owner operator", "fleet manager", "ceo")):
            executed.append(self.tool_search_leads(message))

        # 4. Analytics / campaign performance
        if any(kw in lower for kw in ("campaign", "performance", "analytics", "pipeline", "conversion", "how many", "stats", "overview")):
            executed.append(self.tool_analytics_summary())

        # 5. Business knowledge / objections / pricing
        if any(kw in lower for kw in ("objection", "price", "pricing", "service", "policy", "faq", "strategy")):
            rag_hits = RAGService(self.db).retrieve(message, top_k=3)
            if rag_hits:
                executed.append({"tool": "knowledge_retrieval", "matches": rag_hits})

        # Default fallback so copilot always has live CRM grounding
        if not executed:
            executed.append(self.tool_analytics_summary())
            executed.append(self.tool_top_priority_leads(limit=3))

        return executed

    def _build_offline_reply(self, message: str, tool_results: List[Dict[str, Any]]) -> str:
        sections = []
        for tr in tool_results:
            tname = tr.get("tool")
            if tname == "get_top_priority_leads":
                leads = tr.get("leads", [])
                if leads:
                    lines = ["**Top Priority Leads to Contact Today:**"]
                    for l in leads:
                        lines.append(
                            f"- **{l['name']}** ({l['job_title'] or 'N/A'} @ {l['company'] or 'N/A'}) — "
                            f"Score: **{l['score']}/100 ({l['status']})**, Stage: {l['stage']}, "
                            f"Action: {l['recommended_action'] or 'Reach out today'}"
                        )
                    sections.append("\n".join(lines))
            elif tname == "lookup_lead" and tr.get("found"):
                l = tr["lead"]
                pos = ", ".join(f["explanation"] for f in l.get("positive_factors", [])) or "None recorded"
                neg = ", ".join(f["explanation"] for f in l.get("negative_factors", [])) or "None"
                sections.append(
                    f"**Lead Profile — {l['name']}**\n"
                    f"- Role & Company: {l['job_title'] or 'N/A'} at {l['company'] or 'N/A'}\n"
                    f"- Score: **{l['score']}/100 ({l['temperature']} / {l['qualification_status']})** | Intent: {l['purchase_intent']}\n"
                    f"- Positive Signals: {pos}\n"
                    f"- Negative Signals: {neg}\n"
                    f"- Recommended Action: {l['recommended_action']}"
                )
            elif tname == "draft_outreach":
                d = tr["draft"]
                sections.append(
                    f"**Draft Outreach Email:**\n"
                    f"**Subject:** {d.get('subject') or 'Quick Introduction'}\n\n{d.get('body')}"
                )
            elif tname == "get_analytics_summary":
                sections.append(
                    f"**Live CRM Performance Summary:**\n"
                    f"- Total Leads: **{tr['total_leads']}** (Hot: {tr['hot_leads']}, Warm: {tr['warm_leads']}, Cold: {tr['cold_leads']})\n"
                    f"- Won Deals: **{tr['won_deals']}** | Conversion Rate: **{tr['conversion_rate']}%**\n"
                    f"- Active Pipeline Value: **${tr['pipeline_value']:,.2f}** | Avg Score: **{tr['average_score']}/100**"
                )
            elif tname == "search_leads":
                leads = tr.get("leads", [])
                lines = [f"**Matching Leads ({len(leads)} found):**"]
                for l in leads[:6]:
                    lines.append(
                        f"- **{l['name']}** — {l['job_title'] or 'N/A'} ({l['score']}/100, {l['status']}, {l['stage']})"
                    )
                sections.append("\n".join(lines))
            elif tname == "knowledge_retrieval":
                lines = ["**Relevant Business Knowledge:**"]
                for m in tr.get("matches", [])[:2]:
                    lines.append(f"- [{m['source']}] {m['excerpt'][:250]}")
                sections.append("\n".join(lines))
        return "\n\n".join(sections) if sections else "No matching CRM records found for your query."

    def chat(
        self,
        message: str,
        conversation_id: Optional[int] = None,
        lead_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        if conversation_id:
            conv = (
                self.db.query(CopilotConversation)
                .filter(
                    CopilotConversation.id == conversation_id,
                    CopilotConversation.user_id == self.user.id,
                )
                .first()
            )
        else:
            conv = None

        if not conv:
            conv = CopilotConversation(
                user_id=self.user.id,
                title=(message[:60] + "...") if len(message) > 60 else message,
            )
            self.db.add(conv)
            self.db.flush()

        # Persist user message
        user_msg = CopilotMessage(
            conversation_id=conv.id,
            role="user",
            content=message,
        )
        self.db.add(user_msg)
        self.db.flush()

        # Execute controlled CRM tools
        tool_results = self._run_tools_for_message(message, explicit_lead_id=lead_id)

        # Build recent conversation context
        history = (
            self.db.query(CopilotMessage)
            .filter(CopilotMessage.conversation_id == conv.id)
            .order_by(CopilotMessage.created_at.asc())
            .all()
        )[-8:]

        bk = self.db.query(BusinessKnowledge).first()
        bk_text = (
            f"Business: {bk.company_name} ({bk.niche}). Services: {bk.services}. Pricing: {bk.pricing_plans}. Objections: {bk.objections}."
            if bk
            else "No business profile configured yet."
        )

        reply_text = None
        model_used = "crm_tools_fallback"
        if llm_service.is_configured:
            llm_messages = [
                {
                    "role": "system",
                    "content": (
                        "You are an AI Sales Copilot embedded inside a live CRM platform. "
                        "Use ONLY the verified CRM tool outputs and business knowledge below to answer accurately. "
                        "Be actionable, clear, and concise. Never fabricate leads, numbers, or pricing.\n\n"
                        f"BUSINESS KNOWLEDGE: {bk_text}\n\n"
                        f"LIVE CRM TOOL OUTPUTS:\n{tool_results}"
                    ),
                }
            ]
            for h in history:
                llm_messages.append({"role": h.role, "content": h.content})

            res = llm_service.chat(llm_messages, temperature=0.3, max_tokens=900)
            if res["ok"] and res["content"]:
                reply_text = res["content"]
                model_used = res["model"]

        if not reply_text:
            reply_text = self._build_offline_reply(message, tool_results)

        assistant_msg = CopilotMessage(
            conversation_id=conv.id,
            role="assistant",
            content=reply_text,
            tool_calls_json=tool_results,
        )
        self.db.add(assistant_msg)
        self.db.commit()
        self.db.refresh(conv)
        self.db.refresh(assistant_msg)

        return {
            "conversation_id": conv.id,
            "conversation_title": conv.title,
            "message_id": assistant_msg.id,
            "reply": reply_text,
            "tools_used": [t.get("tool") for t in tool_results],
            "tool_data": tool_results,
            "model": model_used,
            "created_at": assistant_msg.created_at.isoformat(),
        }
