"""Non-destructive migration script that preserves legacy records from sales_assistant.db
into the configured DATABASE_URL (PostgreSQL or SQLite)."""
import os
import sqlite3
from datetime import datetime

from database import SessionLocal, init_db
from models import BusinessKnowledge, Campaign, Lead, Message, Rule, SourceFile, User
from seed_data import seed_platform_data


def migrate_from_legacy_sqlite(legacy_db_path: str = "sales_assistant.db"):
    init_db()
    db = SessionLocal()
    try:
        # Ensure defaults exist first (users, stages, integrations, sequences)
        seed_platform_data(db)

        if not os.path.exists(legacy_db_path):
            print(f"Legacy database {legacy_db_path} not found; skipping legacy import.")
            return

        con = sqlite3.connect(legacy_db_path)
        con.row_factory = sqlite3.Row
        cur = con.cursor()

        existing_tables = {
            r[0]
            for r in cur.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }

        migrated = {"business_knowledge": 0, "rules": 0, "source_files": 0, "leads": 0, "messages": 0}

        # 1. Business Knowledge
        if "business_knowledge" in existing_tables:
            rows = cur.execute("SELECT * FROM business_knowledge").fetchall()
            if rows:
                r = dict(rows[0])
                bk = db.query(BusinessKnowledge).first()
                if bk and r.get("niche"):
                    bk.niche = r.get("niche") or bk.niche
                    bk.services = r.get("services") or bk.services
                    bk.pricing_plans = r.get("pricing_plans") or bk.pricing_plans
                    bk.faqs = r.get("faqs") or bk.faqs
                    bk.objections = r.get("objections") or bk.objections
                    migrated["business_knowledge"] += 1

        # 2. Rules
        if "rules" in existing_tables:
            for row in cur.execute("SELECT * FROM rules").fetchall():
                r = dict(row)
                exists = (
                    db.query(Rule)
                    .filter(
                        Rule.condition_field == r["condition_field"],
                        Rule.condition_value == str(r["condition_value"]),
                    )
                    .first()
                )
                if not exists:
                    db.add(
                        Rule(
                            name=f"Legacy: {r['condition_field']} = {r['condition_value']}",
                            condition_field=r["condition_field"],
                            operator="equals",
                            condition_value=str(r["condition_value"]),
                            score_change=int(r.get("score_change") or 0),
                            weight=1.0,
                            explanation=r.get("explanation") or "Migrated legacy rule",
                        )
                    )
                    migrated["rules"] += 1

        # 3. Source files
        default_campaign = db.query(Campaign).first()
        admin = db.query(User).filter(User.role == "admin").first()
        legacy_source_id = None
        if "source_files" in existing_tables:
            for row in cur.execute("SELECT * FROM source_files").fetchall():
                r = dict(row)
                sf = (
                    db.query(SourceFile)
                    .filter(SourceFile.filename == r["filename"])
                    .first()
                )
                if not sf:
                    sf = SourceFile(
                        filename=r["filename"],
                        file_type="csv",
                        lead_count=int(r.get("lead_count") or 0),
                        imported_count=int(r.get("lead_count") or 0),
                        uploaded_by_id=admin.id if admin else None,
                        campaign_id=default_campaign.id if default_campaign else None,
                    )
                    db.add(sf)
                    db.flush()
                    migrated["source_files"] += 1
                legacy_source_id = sf.id

        # 4. Leads
        lead_id_map = {}
        rep = db.query(User).filter(User.role == "sales_rep").first()
        if "leads" in existing_tables:
            for row in cur.execute("SELECT * FROM leads").fetchall():
                r = dict(row)
                email = (r.get("email") or "").strip().lower()
                existing = None
                if email:
                    existing = db.query(Lead).filter(Lead.email == email).first()
                if existing:
                    lead_id_map[r["id"]] = existing.id
                    continue
                domain = email.split("@")[1] if "@" in email else ""
                company_guess = (
                    domain.split(".")[0].replace("-", " ").title() if domain else None
                )
                score = int(r.get("score") or 0)
                status_val = r.get("status") or ("Hot" if score >= 70 else "Warm" if score >= 40 else "Cold")
                lead = Lead(
                    source_id=legacy_source_id,
                    campaign_id=default_campaign.id if default_campaign else None,
                    assigned_to_id=rep.id if rep else None,
                    name=r.get("name") or "Unknown Lead",
                    email=email or None,
                    company=company_guess,
                    job_title=r.get("job_title"),
                    company_size=r.get("company_size"),
                    industry="Logistics & Trucking",
                    lead_source="Legacy CSV Migration",
                    score=score,
                    status=status_val,
                    pipeline_stage="Qualified" if status_val == "Hot" else "New Lead",
                    deal_value=2400.0 if status_val == "Hot" else (1200.0 if status_val == "Warm" else 600.0),
                )
                db.add(lead)
                db.flush()
                lead_id_map[r["id"]] = lead.id
                migrated["leads"] += 1

        # 5. Messages
        if "messages" in existing_tables:
            for row in cur.execute("SELECT * FROM messages").fetchall():
                r = dict(row)
                mapped_lead_id = lead_id_map.get(r.get("lead_id"))
                if not mapped_lead_id:
                    continue
                exists = (
                    db.query(Message)
                    .filter(
                        Message.lead_id == mapped_lead_id,
                        Message.content == r.get("content"),
                    )
                    .first()
                )
                if not exists and r.get("content"):
                    db.add(
                        Message(
                            lead_id=mapped_lead_id,
                            sender=r.get("sender") or "AI",
                            channel="cold_email",
                            content=r["content"],
                            status="saved",
                        )
                    )
                    migrated["messages"] += 1

        db.commit()
        con.close()
        print(f"Legacy migration complete: {migrated}")
    finally:
        db.close()


if __name__ == "__main__":
    migrate_from_legacy_sqlite()
