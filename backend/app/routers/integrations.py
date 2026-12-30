import smtplib
from datetime import datetime, timezone
from email.message import EmailMessage
from typing import Any, Dict, Optional
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import (
    decrypt_secret_dict,
    encrypt_secret_dict,
    get_current_user,
    log_audit,
    require_admin,
)
from database import get_db
from models import Activity, Integration, Interaction, Lead, Message, User
from schemas import IntegrationConfigureRequest, SendEmailRequest

router = APIRouter(prefix="/api/integrations", tags=["External Integrations"])


def _oauth_env_status(provider: str) -> dict:
    if provider in ("gmail", "google_calendar"):
        ready = bool(settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET)
        return {
            "oauth_supported": True,
            "env_credentials_present": ready,
            "required_env_vars": ["GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET"],
        }
    if provider == "outlook":
        ready = bool(settings.MICROSOFT_CLIENT_ID and settings.MICROSOFT_CLIENT_SECRET)
        return {
            "oauth_supported": True,
            "env_credentials_present": ready,
            "required_env_vars": ["MICROSOFT_CLIENT_ID", "MICROSOFT_CLIENT_SECRET"],
        }
    ready = bool(settings.SMTP_HOST and settings.SMTP_USER and settings.SMTP_PASSWORD)
    return {
        "oauth_supported": False,
        "env_credentials_present": ready,
        "required_env_vars": ["SMTP_HOST", "SMTP_PORT", "SMTP_USER", "SMTP_PASSWORD", "SMTP_FROM_EMAIL"],
    }


def dispatch_email_message(
    db: Session,
    current_user: User,
    lead: Lead,
    subject: str,
    body: str,
    provider: str = "smtp",
    approved: bool = False,
    channel: str = "cold_email",
    request: Optional[Request] = None,
) -> Dict[str, Any]:
    """Shared approval-gated, opt-out-compliant email dispatch engine."""
    if not approved:
        raise HTTPException(
            status_code=400,
            detail="Explicit user approval (approved=true) is required before sending external messages.",
        )
    if lead.opted_out:
        raise HTTPException(
            status_code=400,
            detail="Blocked: This lead has opted out / unsubscribed from email communications.",
        )
    if not lead.email:
        raise HTTPException(status_code=400, detail="Lead does not have an email address.")

    integ = db.query(Integration).filter(Integration.provider == provider).first()
    mode = (integ.settings_json or {}).get("mode", "sandbox") if integ else "sandbox"
    delivery_status = "sandbox_simulated"
    delivery_note = "Recorded via safe sandbox mock adapter (no external email transmitted)."
    error_detail = None

    if integ and integ.status == "connected" and mode == "live" and provider == "smtp":
        creds = decrypt_secret_dict(integ.encrypted_config)
        host = creds.get("smtp_host") or settings.SMTP_HOST
        port = int(creds.get("smtp_port") or settings.SMTP_PORT or 587)
        user = creds.get("smtp_user") or settings.SMTP_USER
        pw = creds.get("smtp_password") or settings.SMTP_PASSWORD
        sender_email = integ.account_email or settings.SMTP_FROM_EMAIL or user

        try:
            msg = EmailMessage()
            msg["Subject"] = subject
            msg["From"] = sender_email
            msg["To"] = lead.email
            msg.set_content(body)
            with smtplib.SMTP(host, port, timeout=15) as server:
                server.starttls()
                server.login(user, pw)
                server.send_message(msg)
            delivery_status = "sent_live"
            delivery_note = f"Delivered via live SMTP ({host})."
        except Exception as exc:
            delivery_status = "failed"
            error_detail = str(exc)
            integ.last_error = error_detail
            db.commit()
    elif integ and integ.status == "connected" and mode == "live":
        delivery_status = "sandbox_simulated"
        delivery_note = (
            f"{provider.title()} OAuth token exchange is not completed in this local environment; "
            "logged safely via sandbox adapter instead of sending externally."
        )

    msg_record = Message(
        lead_id=lead.id,
        user_id=current_user.id,
        sender="User",
        channel=channel,
        subject=subject,
        content=body,
        status="sent" if delivery_status in ("sent_live", "sandbox_simulated") else "failed",
        delivery_metadata={
            "provider": provider,
            "delivery_mode": delivery_status,
            "real_email_sent": delivery_status == "sent_live",
            "note": delivery_note,
            "error": error_detail,
            "recipient": lead.email,
        },
    )
    db.add(msg_record)
    db.add(
        Interaction(
            lead_id=lead.id,
            user_id=current_user.id,
            interaction_type="email",
            title=f"Email ({delivery_status}): {subject}",
            content=delivery_note,
        )
    )
    db.commit()
    db.refresh(msg_record)

    log_audit(
        db,
        action="integration.send_email",
        resource_type="message",
        resource_id=str(msg_record.id),
        user_id=current_user.id,
        details={"provider": provider, "delivery_mode": delivery_status, "lead_id": lead.id},
        request=request,
    )

    return {
        "status": "ok" if delivery_status != "failed" else "error",
        "message_id": msg_record.id,
        "provider": provider,
        "delivery_mode": delivery_status,
        "real_email_sent": delivery_status == "sent_live",
        "note": delivery_note,
        "error": error_detail,
    }


@router.get("")
def list_integrations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items = db.query(Integration).order_by(Integration.id.asc()).all()
    return [
        {
            "id": i.id,
            "provider": i.provider,
            "display_name": i.display_name,
            "status": i.status,
            "account_email": i.account_email,
            "settings": i.settings_json or {},
            "has_stored_credentials": bool(i.encrypted_config),
            "last_error": i.last_error,
            "last_synced_at": i.last_synced_at.isoformat() if i.last_synced_at else None,
            **_oauth_env_status(i.provider),
        }
        for i in items
    ]


@router.get("/deliveries")
def list_email_deliveries(
    limit: int = 50,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return message delivery status and error tracking logs."""
    q = (
        db.query(Message)
        .join(Lead, Message.lead_id == Lead.id)
        .filter(Message.status.in_(["sent", "failed"]))
    )
    if current_user.role != "admin":
        q = q.filter(or_(Lead.assigned_to_id == current_user.id, Lead.assigned_to_id.is_(None)))
    rows = q.order_by(Message.timestamp.desc()).limit(min(limit, 200)).all()
    return [
        {
            "id": m.id,
            "lead_id": m.lead_id,
            "lead_name": m.lead.name if m.lead else None,
            "recipient": (m.delivery_metadata or {}).get("recipient") or (m.lead.email if m.lead else None),
            "subject": m.subject,
            "channel": m.channel,
            "status": m.status,
            "provider": (m.delivery_metadata or {}).get("provider", "smtp"),
            "delivery_mode": (m.delivery_metadata or {}).get("delivery_mode", "sandbox_simulated"),
            "real_email_sent": bool((m.delivery_metadata or {}).get("real_email_sent", False)),
            "note": (m.delivery_metadata or {}).get("note"),
            "error": (m.delivery_metadata or {}).get("error"),
            "timestamp": m.timestamp.isoformat(),
        }
        for m in rows
    ]


@router.get("/unsubscribed")
def list_unsubscribed_leads(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Lead).filter(Lead.opted_out == True)  # noqa: E712
    if current_user.role != "admin":
        q = q.filter(or_(Lead.assigned_to_id == current_user.id, Lead.assigned_to_id.is_(None)))
    leads = q.order_by(Lead.updated_at.desc()).all()
    return [
        {
            "id": l.id,
            "name": l.name,
            "email": l.email,
            "company": l.company,
            "updated_at": l.updated_at.isoformat(),
        }
        for l in leads
    ]


@router.post("/configure")
def configure_integration(
    request: Request,
    payload: IntegrationConfigureRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    integ = db.query(Integration).filter(Integration.provider == payload.provider).first()
    if not integ:
        integ = Integration(
            provider=payload.provider,
            display_name=payload.provider.replace("_", " ").title(),
            created_by_id=admin.id,
        )
        db.add(integ)

    integ.account_email = payload.account_email
    if payload.credentials:
        integ.encrypted_config = encrypt_secret_dict(payload.credentials)

    merged_settings = dict(integ.settings_json or {})
    merged_settings.update(payload.settings or {})
    merged_settings["mode"] = payload.mode
    integ.settings_json = merged_settings

    if payload.mode == "sandbox":
        integ.status = "sandbox"
        integ.last_error = None
    else:
        env_info = _oauth_env_status(payload.provider)
        has_creds = bool(payload.credentials or integ.encrypted_config or env_info["env_credentials_present"])
        if not has_creds:
            integ.status = "disconnected"
            integ.last_error = (
                f"Live mode requires credentials ({', '.join(env_info['required_env_vars'])}). "
                "Switch to sandbox mode for safe local testing or configure credentials."
            )
            db.commit()
            raise HTTPException(status_code=400, detail=integ.last_error)
        integ.status = "connected"
        integ.last_error = None

    integ.last_synced_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.commit()
    db.refresh(integ)

    log_audit(
        db,
        action="integration.configure",
        resource_type="integration",
        resource_id=integ.provider,
        user_id=admin.id,
        details={"mode": payload.mode, "status": integ.status},
        request=request,
    )
    return {
        "status": "ok",
        "provider": integ.provider,
        "connection_status": integ.status,
        "account_email": integ.account_email,
        "mode": payload.mode,
    }


@router.post("/{provider}/disconnect")
def disconnect_integration(
    provider: str,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    integ = db.query(Integration).filter(Integration.provider == provider).first()
    if not integ:
        raise HTTPException(status_code=404, detail="Integration provider not found")
    integ.status = "disconnected"
    integ.encrypted_config = None
    integ.last_error = None
    db.commit()
    return {"status": "ok", "provider": provider, "connection_status": "disconnected"}


@router.post("/send-email")
def send_email_via_integration(
    request: Request,
    payload: SendEmailRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lead = db.query(Lead).filter(Lead.id == payload.lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    return dispatch_email_message(
        db=db,
        current_user=current_user,
        lead=lead,
        subject=payload.subject,
        body=payload.body,
        provider=payload.provider,
        approved=payload.approved,
        channel="cold_email",
        request=request,
    )


@router.post("/unsubscribe/{lead_id}")
def unsubscribe_lead(
    lead_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    lead.opted_out = True
    cancelled = (
        db.query(Activity)
        .filter(Activity.lead_id == lead.id, Activity.status.in_(["pending", "approved"]))
        .update({"status": "cancelled"}, synchronize_session=False)
    )
    db.add(
        Interaction(
            lead_id=lead.id,
            user_id=current_user.id,
            interaction_type="system",
            title="Lead Unsubscribed / Opted Out",
            content=f"Opt-out recorded; {cancelled} pending follow-ups automatically cancelled.",
        )
    )
    db.commit()
    return {"status": "ok", "lead_id": lead.id, "opted_out": True, "cancelled_activities": cancelled}


@router.post("/resubscribe/{lead_id}")
def resubscribe_lead(
    lead_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    lead.opted_out = False
    db.add(
        Interaction(
            lead_id=lead.id,
            user_id=current_user.id,
            interaction_type="system",
            title="Lead Re-Subscribed",
            content=f"Opt-out cleared by {current_user.full_name} following customer consent.",
        )
    )
    db.commit()
    log_audit(
        db,
        action="integration.resubscribe",
        resource_type="lead",
        resource_id=str(lead.id),
        user_id=current_user.id,
        request=request,
    )
    return {"status": "ok", "lead_id": lead.id, "opted_out": False}
