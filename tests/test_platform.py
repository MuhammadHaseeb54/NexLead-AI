import io
from datetime import datetime, timedelta, timezone
import pandas as pd


def _auth_header(client, email, password):
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_and_legacy_endpoints(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "healthy"

    # Legacy summary endpoint still works
    r2 = client.get("/analytics/summary")
    assert r2.status_code == 200
    assert "total_leads" in r2.json()


def test_authentication_and_rbac(client):
    # Unauthenticated blocked on protected endpoint
    assert client.get("/api/leads").status_code == 401

    # Bad password rejected
    assert (
        client.post(
            "/api/auth/login",
            json={"email": "admin@salespro.ai", "password": "wrong"},
        ).status_code
        == 401
    )

    # Admin login succeeds
    admin_hdr = _auth_header(client, "admin@salespro.ai", "Admin123!")
    me = client.get("/api/auth/me", headers=admin_hdr)
    assert me.status_code == 200
    assert me.json()["role"] == "admin"

    # Sales rep login succeeds
    rep_hdr = _auth_header(client, "rep@salespro.ai", "Sales123!")
    # Sales rep blocked on admin-only endpoint
    r_forbidden = client.get("/api/audit-logs", headers=rep_hdr)
    assert r_forbidden.status_code == 403

    # Admin allowed on audit-logs
    r_ok = client.get("/api/audit-logs", headers=admin_hdr)
    assert r_ok.status_code == 200

    # New registration works and defaults to sales_rep
    reg = client.post(
        "/api/auth/register",
        json={
            "full_name": "Jordan Lee",
            "email": "jordan@salespro.ai",
            "password": "Password123!",
            "role": "admin",
        },
    )
    assert reg.status_code == 201
    assert reg.json()["user"]["role"] == "sales_rep"


def test_csv_and_excel_upload_with_validation(client):
    admin_hdr = _auth_header(client, "admin@salespro.ai", "Admin123!")

    # CSV without company_size (reproduces legacy sample.csv bug) + 1 invalid email + 1 duplicate
    csv_content = (
        "name,email,job_title\n"
        "Alice Freight,alice@freight.com,Owner Operator\n"
        "Bob Hauler,bob@hauler.com,Fleet Manager\n"
        "Bad Email,not-an-email,CEO\n"
        "Alice Dup,alice@freight.com,Owner Operator\n"
    )
    r = client.post(
        "/api/leads/import",
        headers=admin_hdr,
        files={"file": ("test_leads.csv", csv_content.encode("utf-8"), "text/csv")},
    )
    assert r.status_code == 200, r.text
    summary = r.json()
    assert summary["total_records"] == 4
    assert summary["imported_records"] == 2
    assert summary["duplicate_records"] == 1
    assert summary["invalid_records"] == 1

    # Excel upload (.xlsx)
    df = pd.DataFrame(
        [
            {"full_name": "Carlos Fleet", "email": "carlos@fleet.io", "job_title": "CEO", "company_size": 12, "industry": "Logistics"},
        ]
    )
    buf = io.BytesIO()
    df.to_excel(buf, index=False, engine="openpyxl")
    r_xlsx = client.post(
        "/api/leads/import",
        headers=admin_hdr,
        files={
            "file": (
                "leads.xlsx",
                buf.getvalue(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert r_xlsx.status_code == 200, r_xlsx.text
    assert r_xlsx.json()["imported_records"] == 1

    # Export CSV & XLSX
    assert client.get("/api/leads/export?format=csv", headers=admin_hdr).status_code == 200
    assert client.get("/api/leads/export?format=xlsx", headers=admin_hdr).status_code == 200


def test_lead_crud_scoring_and_profile(client):
    admin_hdr = _auth_header(client, "admin@salespro.ai", "Admin123!")

    # Create high-value lead
    r = client.post(
        "/api/leads",
        headers=admin_hdr,
        json={
            "name": "Elena Vance",
            "email": "elena@vancelogistics.com",
            "phone": "+1-555-0199",
            "company": "Vance Logistics",
            "job_title": "Owner Operator",
            "company_size": 8,
            "industry": "Logistics",
            "deal_value": 5000,
        },
    )
    assert r.status_code == 201, r.text
    lead = r.json()
    lead_id = lead["id"]
    assert lead["score"] >= 70
    assert lead["status"] == "Hot"

    # Duplicate email conflict
    r_dup = client.post(
        "/api/leads",
        headers=admin_hdr,
        json={"name": "Dup", "email": "elena@vancelogistics.com"},
    )
    assert r_dup.status_code == 409

    # Detailed explainable scoring
    sc = client.post(f"/api/scoring/evaluate/{lead_id}", headers=admin_hdr)
    assert sc.status_code == 200
    sc_data = sc.json()
    assert 0 <= sc_data["total_score"] <= 100
    assert len(sc_data["positive_factors"]) >= 2
    assert sc_data["recommended_action"]

    # Add note and check unified profile
    n = client.post(
        f"/api/leads/{lead_id}/notes",
        headers=admin_hdr,
        json={"title": "Discovery Call", "content": "Needs 8 trucks dispatched next month."},
    )
    assert n.status_code == 201

    prof = client.get(f"/api/leads/{lead_id}/profile", headers=admin_hdr)
    assert prof.status_code == 200
    assert len(prof.json()["timeline"]) >= 2


def test_pipeline_and_campaigns(client):
    admin_hdr = _auth_header(client, "admin@salespro.ai", "Admin123!")
    leads = client.get("/api/leads", headers=admin_hdr).json()["items"]
    lead_id = leads[0]["id"]

    # Move stage to Negotiation then Won
    mv = client.put(
        f"/api/pipeline/{lead_id}/stage",
        headers=admin_hdr,
        json={"to_stage": "Negotiation", "deal_value": 6500, "reason": "Pricing proposal sent"},
    )
    assert mv.status_code == 200
    assert mv.json()["to_stage"] == "Negotiation"

    hist = client.get(f"/api/pipeline/{lead_id}/history", headers=admin_hdr)
    assert hist.status_code == 200
    assert len(hist.json()) >= 1

    board = client.get("/api/pipeline", headers=admin_hdr)
    assert board.status_code == 200
    assert len(board.json()["stages"]) == 8

    # Campaign create & list
    camp = client.post(
        "/api/campaigns",
        headers=admin_hdr,
        json={"name": "Q2 Enterprise Fleets", "channel": "LinkedIn", "budget": 3000},
    )
    assert camp.status_code == 201
    assert len(client.get("/api/campaigns", headers=admin_hdr).json()) >= 2


def test_copilot_rag_and_outreach(client):
    admin_hdr = _auth_header(client, "admin@salespro.ai", "Admin123!")
    leads = client.get("/api/leads", headers=admin_hdr).json()["items"]
    lead_id = leads[0]["id"]

    # AI Sales Copilot with DB tools
    cp = client.post(
        "/api/copilot/chat",
        headers=admin_hdr,
        json={"message": "Which leads should I contact today? Show analytics too.", "lead_id": lead_id},
    )
    assert cp.status_code == 200, cp.text
    cp_data = cp.json()
    assert cp_data["reply"]
    assert "get_top_priority_leads" in cp_data["tools_used"]
    assert len(client.get("/api/copilot/conversations", headers=admin_hdr).json()) >= 1

    # RAG Document Upload & Grounded Query
    doc_bytes = (
        "Dispatch Policy & Pricing Guide.\n"
        "Our Enterprise Dispatch plan costs 6.5% per load with dedicated 24/7 support and IFTA filing.\n"
        "Refund policy: Clients may cancel anytime with 7 days written notice."
    ).encode("utf-8")
    up = client.post(
        "/api/knowledge/upload",
        headers=admin_hdr,
        data={"category": "pricing"},
        files={"file": ("pricing_guide.txt", doc_bytes, "text/plain")},
    )
    assert up.status_code == 201, up.text
    assert up.json()["chunk_count"] >= 1

    q_hit = client.post(
        "/api/knowledge/query",
        headers=admin_hdr,
        json={"question": "What is the refund policy and Enterprise Dispatch plan price?"},
    )
    assert q_hit.status_code == 200
    assert q_hit.json()["grounded"] is True
    assert len(q_hit.json()["citations"]) >= 1

    q_miss = client.post(
        "/api/knowledge/query",
        headers=admin_hdr,
        json={"question": "What is the nuclear fission temperature on Mars?"},
    )
    assert q_miss.status_code == 200
    assert q_miss.json()["grounded"] is False

    # Smart Outreach Generation & Save
    out = client.post(
        "/api/outreach/generate",
        headers=admin_hdr,
        json={
            "lead_id": lead_id,
            "channel": "linkedin",
            "tone": "friendly",
            "length": "short",
            "variations": 2,
        },
    )
    assert out.status_code == 200
    assert len(out.json()["variations"]) == 2

    saved = client.post(
        "/api/outreach/save",
        headers=admin_hdr,
        json={
            "lead_id": lead_id,
            "channel": "linkedin",
            "tone": "friendly",
            "length": "short",
            "content": out.json()["variations"][0]["body"],
            "status": "saved",
        },
    )
    assert saved.status_code == 200
    assert len(client.get(f"/api/outreach/history?lead_id={lead_id}", headers=admin_hdr).json()) >= 1


def test_followups_integrations_and_optout(client):
    admin_hdr = _auth_header(client, "admin@salespro.ai", "Admin123!")
    leads = client.get("/api/leads", headers=admin_hdr).json()["items"]
    lead_id = leads[0]["id"]

    # Enroll in default 7-day sequence
    seqs = client.get("/api/sequences", headers=admin_hdr).json()
    assert len(seqs) >= 1
    enroll = client.post(
        f"/api/sequences/{seqs[0]['id']}/enroll",
        headers=admin_hdr,
        json={"lead_id": lead_id},
    )
    assert enroll.status_code == 200
    assert enroll.json()["scheduled_count"] == 4

    # Approve first activity
    act_id = enroll.json()["activities"][0]["id"]
    appr = client.post(f"/api/activities/{act_id}/approve", headers=admin_hdr)
    assert appr.status_code == 200
    assert appr.json()["status"] == "approved"

    # Integration send requires approval=True
    blocked = client.post(
        "/api/integrations/send-email",
        headers=admin_hdr,
        json={"lead_id": lead_id, "subject": "Hello", "body": "Test", "approved": False},
    )
    assert blocked.status_code == 400

    # Approved send uses transparent sandbox adapter
    sent = client.post(
        "/api/integrations/send-email",
        headers=admin_hdr,
        json={"lead_id": lead_id, "subject": "Hello", "body": "Test", "approved": True},
    )
    assert sent.status_code == 200
    assert sent.json()["real_email_sent"] is False
    assert sent.json()["delivery_mode"] == "sandbox_simulated"

    # Unsubscribe / opt-out cancels remaining activities and blocks future sends
    unsub = client.post(f"/api/integrations/unsubscribe/{lead_id}", headers=admin_hdr)
    assert unsub.status_code == 200
    assert unsub.json()["cancelled_activities"] >= 1

    blocked_optout = client.post(
        "/api/integrations/send-email",
        headers=admin_hdr,
        json={"lead_id": lead_id, "subject": "Again", "body": "Test", "approved": True},
    )
    assert blocked_optout.status_code == 400


def test_ml_data_readiness_and_real_training(client):
    admin_hdr = _auth_header(client, "admin@salespro.ai", "Admin123!")

    # Initially insufficient Won/Lost outcomes -> MUST NOT train on fake labels
    st = client.get("/api/predictions/status", headers=admin_hdr).json()
    assert st["is_ready_for_ml"] is False
    tr_fail = client.post("/api/predictions/train", headers=admin_hdr).json()
    assert tr_fail["trained"] is False

    # Prediction falls back transparently to rules engine
    leads = client.get("/api/leads", headers=admin_hdr).json()["items"]
    pred_fb = client.post(f"/api/predictions/lead/{leads[0]['id']}", headers=admin_hdr).json()
    assert pred_fb["is_fallback_rule_based"] is True

    # Now create 22 genuine Won/Lost closed outcomes to validate full ML training pipeline
    for i in range(11):
        client.post(
            "/api/leads",
            headers=admin_hdr,
            json={
                "name": f"Won Carrier {i}",
                "email": f"won{i}@carrier.com",
                "job_title": "Owner Operator",
                "company_size": 10 + i,
                "deal_value": 4000 + i * 200,
                "pipeline_stage": "Won",
            },
        )
        client.post(
            "/api/leads",
            headers=admin_hdr,
            json={
                "name": f"Lost Lead {i}",
                "email": f"lost{i}@driver.com",
                "job_title": "Driver",
                "company_size": 1,
                "deal_value": 300,
                "pipeline_stage": "Lost",
            },
        )

    tr_ok = client.post("/api/predictions/train", headers=admin_hdr).json()
    assert tr_ok["trained"] is True
    assert tr_ok["sample_count"] >= 22
    assert len(tr_ok["evaluations"]) == 3
    for ev in tr_ok["evaluations"]:
        assert 0.0 <= ev["accuracy"] <= 1.0
        assert 0.0 <= ev["roc_auc"] <= 1.0
        assert 0.0 <= ev["brier_score"] <= 1.0

    # Now prediction uses real trained ML artifact!
    pred_ml = client.post(f"/api/predictions/lead/{leads[0]['id']}", headers=admin_hdr).json()
    assert pred_ml["is_fallback_rule_based"] is False
    assert 0.0 <= pred_ml["conversion_probability"] <= 1.0

    # Analytics endpoints reflect real database totals
    ov = client.get("/api/analytics/overview", headers=admin_hdr).json()
    assert ov["won_deals"] >= 11
    assert ov["lost_deals"] >= 11
    assert client.get("/api/analytics/leads", headers=admin_hdr).status_code == 200
    assert client.get("/api/analytics/conversions", headers=admin_hdr).status_code == 200


def test_pipeline_analytics_sequences_and_delivery_logs(client):
    admin_hdr = _auth_header(client, "admin@salespro.ai", "Admin123!")

    # 1. Pipeline analytics endpoint
    pa = client.get("/api/pipeline/analytics", headers=admin_hdr)
    assert pa.status_code == 200
    pa_data = pa.json()
    assert pa_data["total_deals"] >= 1
    assert len(pa_data["stages"]) == 8

    # 2. Custom Sequence CRUD (create, update, delete)
    seq_create = client.post(
        "/api/sequences",
        headers=admin_hdr,
        json={
            "name": "Fast 3-Day Outreach",
            "description": "Quick follow-up",
            "steps": [
                {"day_offset": 1, "channel": "email", "title": "Day 1 Intro", "template_prompt": "Intro"},
                {"day_offset": 3, "channel": "email", "title": "Day 3 Bump", "template_prompt": "Bump"},
            ],
        },
    )
    assert seq_create.status_code == 201
    seq_id = seq_create.json()["id"]

    seq_upd = client.put(
        f"/api/sequences/{seq_id}",
        headers=admin_hdr,
        json={
            "name": "Fast 5-Day Outreach",
            "description": "Updated cadence",
            "steps": [
                {"day_offset": 1, "channel": "email", "title": "Day 1 Intro", "template_prompt": "Intro"},
                {"day_offset": 5, "channel": "email", "title": "Day 5 Close", "template_prompt": "Close"},
            ],
        },
    )
    assert seq_upd.status_code == 200
    assert seq_upd.json()["name"] == "Fast 5-Day Outreach"

    # 3. Create activity, enforce approval gate on /send, approve, then dispatch
    leads = client.get("/api/leads", headers=admin_hdr).json()["items"]
    active_lead = next(l for l in leads if not l["opted_out"] and l["email"])
    act = client.post(
        "/api/activities",
        headers=admin_hdr,
        json={
            "lead_id": active_lead["id"],
            "title": "Follow-up Dispatch Check",
            "description": "Checking in on fleet needs",
            "due_date": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(),
            "requires_approval": True,
        },
    ).json()
    act_id = act["id"]

    # Unapproved send MUST fail with 400
    assert client.post(f"/api/activities/{act_id}/send", headers=admin_hdr).status_code == 400

    # Approve then send -> succeeds with sandbox_simulated
    assert client.post(f"/api/activities/{act_id}/approve", headers=admin_hdr).status_code == 200
    sent_act = client.post(f"/api/activities/{act_id}/send", headers=admin_hdr)
    assert sent_act.status_code == 200
    assert sent_act.json()["activity"]["status"] == "sent"
    assert sent_act.json()["delivery"]["real_email_sent"] is False

    # 4. Delivery logs, unsubscribed list, and resubscribe flow
    deliveries = client.get("/api/integrations/deliveries", headers=admin_hdr)
    assert deliveries.status_code == 200
    assert len(deliveries.json()) >= 1

    unsub_list = client.get("/api/integrations/unsubscribed", headers=admin_hdr)
    assert unsub_list.status_code == 200
    assert len(unsub_list.json()) >= 1
    opted_lead_id = unsub_list.json()[0]["id"]

    resub = client.post(f"/api/integrations/resubscribe/{opted_lead_id}", headers=admin_hdr)
    assert resub.status_code == 200
    assert resub.json()["opted_out"] is False

    # 5. Cleanup custom sequence
    assert client.delete(f"/api/sequences/{seq_id}", headers=admin_hdr).status_code == 200

