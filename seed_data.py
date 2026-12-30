"""Seed default users, pipeline stages, business knowledge, scoring rules, and follow-up sequences."""
from database import SessionLocal, init_db
from app.core.security import hash_password
from models import (
    BusinessKnowledge,
    Campaign,
    FollowUpSequence,
    Integration,
    PipelineStage,
    Rule,
    User,
)

DEFAULT_STAGES = [
    ("New Lead", 0, "#64748b", False, False),
    ("Qualified", 1, "#6366f1", False, False),
    ("Contacted", 2, "#3b82f6", False, False),
    ("Interested", 3, "#06b6d4", False, False),
    ("Meeting Scheduled", 4, "#8b5cf6", False, False),
    ("Negotiation", 5, "#f59e0b", False, False),
    ("Won", 6, "#10b981", True, False),
    ("Lost", 7, "#ef4444", False, True),
]


def seed_platform_data(db=None):
    close_after = False
    if db is None:
        init_db()
        db = SessionLocal()
        close_after = True

    try:
        # 1. Default Admin & Sales Rep Accounts
        if not db.query(User).filter(User.email == "admin@salespro.ai").first():
            db.add(
                User(
                    full_name="Platform Administrator",
                    email="admin@salespro.ai",
                    password_hash=hash_password("Admin123!"),
                    role="admin",
                    job_title="VP of Revenue Operations",
                )
            )
        if not db.query(User).filter(User.email == "rep@salespro.ai").first():
            db.add(
                User(
                    full_name="Alex Rivera",
                    email="rep@salespro.ai",
                    password_hash=hash_password("Sales123!"),
                    role="sales_rep",
                    job_title="Senior Account Executive",
                )
            )
        db.flush()

        # 2. Default 8 Pipeline Stages
        for name, order_idx, color, is_won, is_lost in DEFAULT_STAGES:
            if not db.query(PipelineStage).filter(PipelineStage.name == name).first():
                db.add(
                    PipelineStage(
                        name=name,
                        order_index=order_idx,
                        color=color,
                        is_closed_won=is_won,
                        is_closed_lost=is_lost,
                    )
                )

        # 3. Default Business Knowledge (fixing legacy objections column bug!)
        if not db.query(BusinessKnowledge).first():
            db.add(
                BusinessKnowledge(
                    company_name="NexLead AI",
                    niche="Truck Dispatching & Logistics",
                    services="Load finding, Rate negotiation, Document management (BOL/POD), Factoring coordination, and IFTA reporting.",
                    pricing_plans="Tier 1: 5% per load (Standard Dispatch). Tier 2: 8% per load (Full-Service + Factoring & Back-Office Support).",
                    faqs="Q: What is your dispatch fee? A: 5% to 8% per load depending on tier.\nQ: Do you enforce forced dispatch? A: Never, carriers always choose their loads.",
                    objections="Fee too high: On average our rate negotiation secures 12-15% higher RPM, more than offsetting the dispatch fee.",
                    value_proposition="Keep trucks rolling with top-paying freight and zero back-office headaches.",
                    target_icp="Owner Operators, Fleet Managers, and Carrier CEOs with 1-50 trucks across the US.",
                    tone_guidelines="Direct, respectful of driver time, ROI-focused, transparent pricing.",
                )
            )

        # 4. Default Scoring Rules
        if not db.query(Rule).first():
            rules = [
                Rule(
                    name="Owner Operator High Intent",
                    condition_field="job_title",
                    operator="contains",
                    condition_value="Owner Operator",
                    score_change=40,
                    weight=1.0,
                    explanation="High intent: Individual truck owners typically need immediate dispatch support.",
                ),
                Rule(
                    name="Fleet Manager High Value",
                    condition_field="job_title",
                    operator="contains",
                    condition_value="Fleet Manager",
                    score_change=35,
                    weight=1.0,
                    explanation="High value: Fleet managers control multiple trucks and recurring volume.",
                ),
                Rule(
                    name="Executive Decision Maker",
                    condition_field="job_title",
                    operator="contains",
                    condition_value="CEO",
                    score_change=30,
                    weight=1.0,
                    explanation="Executive buyer: Direct budget authority for dispatch contracts.",
                ),
                Rule(
                    name="Mid-to-Large Fleet Size",
                    condition_field="company_size",
                    operator="gte",
                    condition_value="5",
                    score_change=25,
                    weight=1.0,
                    explanation="Strong fleet capacity (5+ trucks) increases monthly revenue potential.",
                ),
                Rule(
                    name="Small Fleet Onboarding Fit",
                    condition_field="company_size",
                    operator="gte",
                    condition_value="1",
                    score_change=15,
                    weight=1.0,
                    explanation="Verified active fleet size enables fast onboarding.",
                ),
                Rule(
                    name="Verified Business Email",
                    condition_field="email",
                    operator="contains",
                    condition_value="@",
                    score_change=10,
                    weight=1.0,
                    explanation="Reachable direct email contact available.",
                ),
                Rule(
                    name="Driver Non-Decision Maker",
                    condition_field="job_title",
                    operator="equals",
                    condition_value="Driver",
                    score_change=-15,
                    weight=1.0,
                    explanation="Company drivers rarely control carrier dispatching contracts.",
                ),
            ]
            db.add_all(rules)

        # 5. Default Campaign
        admin = db.query(User).filter(User.role == "admin").first()
        if not db.query(Campaign).first():
            db.add(
                Campaign(
                    name="Q1 Carrier Dispatch Outreach",
                    description="Primary outbound campaign targeting Owner Operators and Fleet Managers.",
                    channel="Email & Phone",
                    status="active",
                    target_audience="US Trucking Carriers",
                    budget=2500.0,
                    created_by_id=admin.id if admin else None,
                )
            )

        # 6. Default Follow-up Sequence
        if not db.query(FollowUpSequence).first():
            db.add(
                FollowUpSequence(
                    name="Standard 7-Day Dispatch Nurture",
                    description="4-touch sequence balancing value, proof points, and clear call-to-action.",
                    steps_json=[
                        {
                            "day_offset": 1,
                            "channel": "email",
                            "title": "Day 1: Initial Personalized Outreach",
                            "template_prompt": "Introduce our dispatch service tailored to their role and fleet.",
                        },
                        {
                            "day_offset": 3,
                            "channel": "email",
                            "title": "Day 3: First Follow-Up & Rate Proof",
                            "template_prompt": "Follow up concisely highlighting no forced dispatch and strong lane rates.",
                        },
                        {
                            "day_offset": 5,
                            "channel": "email",
                            "title": "Day 5: Share Service Breakdown",
                            "template_prompt": "Share details on BOL/POD handling, IFTA support, and transparent pricing.",
                        },
                        {
                            "day_offset": 7,
                            "channel": "email",
                            "title": "Day 7: Final Check-in",
                            "template_prompt": "Polite final check-in offering a quick 10-minute lane evaluation call.",
                        },
                    ],
                    created_by_id=admin.id if admin else None,
                )
            )

        # 7. Default Integration Entries
        default_integrations = [
            ("gmail", "Gmail API (Google Workspace)"),
            ("outlook", "Microsoft Outlook / Graph API"),
            ("google_calendar", "Google Calendar"),
            ("smtp", "SMTP Email Delivery"),
        ]
        for provider, display_name in default_integrations:
            if not db.query(Integration).filter(Integration.provider == provider).first():
                db.add(
                    Integration(
                        provider=provider,
                        display_name=display_name,
                        status="disconnected",
                        settings_json={"mode": "sandbox", "require_approval": True},
                        created_by_id=admin.id if admin else None,
                    )
                )

        db.commit()
    finally:
        if close_after:
            db.close()


def seed_truck_dispatch_data():
    """Backward-compatible entry point."""
    seed_platform_data()
    print("Database seeding complete.")


if __name__ == "__main__":
    seed_truck_dispatch_data()
