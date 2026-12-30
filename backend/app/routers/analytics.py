from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from database import get_db
from models import Campaign, Lead, PipelineStage, User

router = APIRouter(prefix="/api/analytics", tags=["Sales Analytics & Reporting"])


def _scoped_leads(db: Session, user: User, days: Optional[int] = None):
    q = db.query(Lead)
    if user.role != "admin":
        q = q.filter(or_(Lead.assigned_to_id == user.id, Lead.assigned_to_id.is_(None)))
    if days is not None and days > 0:
        cutoff = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=days)
        q = q.filter(Lead.created_at >= cutoff)
    return q.all()


@router.get("/overview")
def analytics_overview(
    days: Optional[int] = Query(None, ge=1, le=3650),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    leads = _scoped_leads(db, current_user, days=days)
    total = len(leads)
    new_leads = sum(1 for l in leads if l.pipeline_stage == "New Lead")
    qualified = sum(1 for l in leads if l.qualification_status == "Sales Qualified" or l.pipeline_stage == "Qualified")
    hot = sum(1 for l in leads if l.status == "Hot")
    warm = sum(1 for l in leads if l.status == "Warm")
    cold = sum(1 for l in leads if l.status == "Cold")
    won = sum(1 for l in leads if l.pipeline_stage == "Won")
    lost = sum(1 for l in leads if l.pipeline_stage == "Lost")
    opportunities = sum(1 for l in leads if l.pipeline_stage not in ("New Lead", "Lost"))
    pipeline_value = sum(float(l.deal_value or 0.0) for l in leads if l.pipeline_stage != "Lost")
    won_revenue = sum(float(l.deal_value or 0.0) for l in leads if l.pipeline_stage == "Won")
    avg_score = round(sum(l.score for l in leads) / total, 1) if total else 0.0
    conversion_rate = round((won / total) * 100, 1) if total else 0.0
    readiness = round((hot / total) * 100, 1) if total else 0.0

    return {
        "total_leads": total,
        "new_leads": new_leads,
        "qualified_leads": qualified,
        "hot_leads": hot,
        "warm_leads": warm,
        "cold_leads": cold,
        "total_opportunities": opportunities,
        "won_deals": won,
        "lost_deals": lost,
        "conversion_rate": conversion_rate,
        "pipeline_value": round(pipeline_value, 2),
        "won_revenue": round(won_revenue, 2),
        "average_lead_score": avg_score,
        "readiness_rate": readiness,
    }


@router.get("/leads")
def analytics_leads_charts(
    days: Optional[int] = Query(None, ge=1, le=3650),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    leads = _scoped_leads(db, current_user, days=days)

    # 1. Score distribution buckets
    buckets = {"0-19": 0, "20-39": 0, "40-59": 0, "60-79": 0, "80-100": 0}
    for l in leads:
        s = l.score or 0
        if s < 20:
            buckets["0-19"] += 1
        elif s < 40:
            buckets["20-39"] += 1
        elif s < 60:
            buckets["40-59"] += 1
        elif s < 80:
            buckets["60-79"] += 1
        else:
            buckets["80-100"] += 1

    # 2. Temperature distribution
    temp_counts = {"Hot": 0, "Warm": 0, "Cold": 0}
    for l in leads:
        t = l.status if l.status in temp_counts else "Cold"
        temp_counts[t] += 1

    # 3. Lead source analysis
    source_counts = defaultdict(lambda: {"count": 0, "hot": 0, "won": 0})
    for l in leads:
        src = l.lead_source or "Unknown"
        source_counts[src]["count"] += 1
        if l.status == "Hot":
            source_counts[src]["hot"] += 1
        if l.pipeline_stage == "Won":
            source_counts[src]["won"] += 1

    # 4. Pipeline distribution
    stages = db.query(PipelineStage).order_by(PipelineStage.order_index.asc()).all()
    stage_map = {s.name: {"stage": s.name, "color": s.color, "count": 0, "value": 0.0} for s in stages}
    for l in leads:
        st = l.pipeline_stage if l.pipeline_stage in stage_map else "New Lead"
        if st in stage_map:
            stage_map[st]["count"] += 1
            stage_map[st]["value"] = round(stage_map[st]["value"] + float(l.deal_value or 0.0), 2)

    return {
        "score_distribution": [{"range": k, "count": v} for k, v in buckets.items()],
        "temperature_distribution": [
            {"name": "Hot", "value": temp_counts["Hot"], "color": "#ef4444"},
            {"name": "Warm", "value": temp_counts["Warm"], "color": "#f59e0b"},
            {"name": "Cold", "value": temp_counts["Cold"], "color": "#64748b"},
        ],
        "source_analysis": [
            {"source": k, **v} for k, v in sorted(source_counts.items(), key=lambda x: x[1]["count"], reverse=True)
        ],
        "pipeline_distribution": list(stage_map.values()),
    }


@router.get("/conversions")
def analytics_conversions_and_team(
    days: Optional[int] = Query(None, ge=1, le=3650),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    leads = _scoped_leads(db, current_user, days=days)

    # Monthly trend from real lead created_at timestamps
    monthly = defaultdict(lambda: {"month": "", "leads": 0, "qualified": 0, "won": 0, "revenue": 0.0})
    for l in leads:
        mkey = l.created_at.strftime("%Y-%m") if l.created_at else "Unknown"
        monthly[mkey]["month"] = mkey
        monthly[mkey]["leads"] += 1
        if l.status == "Hot" or l.pipeline_stage in ("Qualified", "Negotiation", "Won"):
            monthly[mkey]["qualified"] += 1
        if l.pipeline_stage == "Won":
            monthly[mkey]["won"] += 1
            monthly[mkey]["revenue"] = round(monthly[mkey]["revenue"] + float(l.deal_value or 0.0), 2)

    monthly_list = [monthly[k] for k in sorted(monthly.keys())]
    for row in monthly_list:
        row["conversion_rate"] = round((row["won"] / row["leads"]) * 100, 1) if row["leads"] else 0.0

    # Campaign performance
    campaigns = db.query(Campaign).all()
    campaign_perf = []
    for c in campaigns:
        c_leads = [l for l in leads if l.campaign_id == c.id]
        won = sum(1 for l in c_leads if l.pipeline_stage == "Won")
        hot = sum(1 for l in c_leads if l.status == "Hot")
        val = sum(float(l.deal_value or 0) for l in c_leads if l.pipeline_stage != "Lost")
        campaign_perf.append(
            {
                "id": c.id,
                "name": c.name,
                "status": c.status,
                "leads": len(c_leads),
                "hot_leads": hot,
                "won_deals": won,
                "conversion_rate": round((won / len(c_leads)) * 100, 1) if c_leads else 0.0,
                "pipeline_value": round(val, 2),
            }
        )

    # Sales Rep performance
    users = db.query(User).all()
    rep_perf = []
    for u in users:
        u_leads = [l for l in leads if l.assigned_to_id == u.id]
        won = sum(1 for l in u_leads if l.pipeline_stage == "Won")
        hot = sum(1 for l in u_leads if l.status == "Hot")
        val = sum(float(l.deal_value or 0) for l in u_leads if l.pipeline_stage == "Won")
        avg_s = round(sum(l.score for l in u_leads) / len(u_leads), 1) if u_leads else 0.0
        rep_perf.append(
            {
                "user_id": u.id,
                "name": u.full_name,
                "role": u.role,
                "assigned_leads": len(u_leads),
                "hot_leads": hot,
                "won_deals": won,
                "won_revenue": round(val, 2),
                "average_score": avg_s,
                "conversion_rate": round((won / len(u_leads)) * 100, 1) if u_leads else 0.0,
            }
        )

    return {
        "monthly_performance": monthly_list,
        "campaign_performance": campaign_perf,
        "rep_performance": rep_perf,
    }
