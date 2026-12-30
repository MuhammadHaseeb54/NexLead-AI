import io
import re
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
from fastapi import HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.core.config import settings
from models import Interaction, Lead, SourceFile
from rules_engine import SalesRuleEngine

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

COLUMN_ALIASES = {
    "full_name": "name",
    "lead_name": "name",
    "contact_name": "name",
    "name": "name",
    "email": "email",
    "email_address": "email",
    "phone": "phone",
    "phone_number": "phone",
    "mobile": "phone",
    "company": "company",
    "company_name": "company",
    "organization": "company",
    "job_title": "job_title",
    "title": "job_title",
    "role": "job_title",
    "company_size": "company_size",
    "fleet_size": "company_size",
    "employees": "company_size",
    "industry": "industry",
    "website": "website",
    "url": "website",
    "location": "location",
    "city": "location",
    "state": "location",
    "lead_source": "lead_source",
    "source": "lead_source",
    "budget": "budget",
    "deal_value": "deal_value",
    "business_requirements": "business_requirements",
    "requirements": "business_requirements",
    "notes": "business_requirements",
}


def _clean_str(val: Any) -> Optional[str]:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    s = str(val).strip()
    return s if s and s.lower() != "nan" else None


def _parse_int(val: Any) -> Tuple[Optional[int], Optional[str]]:
    s = _clean_str(val)
    if s is None:
        return None, None
    try:
        cleaned = re.sub(r"[^\d.\-]", "", s)
        if not cleaned:
            return None, f"Invalid integer value '{s}'"
        num = int(float(cleaned))
        if num < 0:
            return None, f"Negative size '{s}' is not allowed"
        return num, None
    except ValueError:
        return None, f"Invalid integer value '{s}'"


def _parse_float(val: Any) -> Tuple[Optional[float], Optional[str]]:
    s = _clean_str(val)
    if s is None:
        return None, None
    try:
        cleaned = re.sub(r"[^\d.\-]", "", s)
        if not cleaned:
            return None, f"Invalid numeric value '{s}'"
        num = float(cleaned)
        if num < 0:
            return None, f"Negative amount '{s}' is not allowed"
        return num, None
    except ValueError:
        return None, f"Invalid numeric value '{s}'"


async def import_leads_from_file(
    file: UploadFile,
    db: Session,
    uploaded_by_id: Optional[int] = None,
    campaign_id: Optional[int] = None,
    assigned_to_id: Optional[int] = None,
) -> Dict[str, Any]:
    filename = file.filename or "upload.csv"
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ("csv", "xlsx", "xls"):
        raise HTTPException(
            status_code=400,
            detail="Unsupported file type. Please upload a .csv, .xlsx, or .xls file.",
        )

    contents = await file.read()
    if not contents:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(contents) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB.",
        )

    try:
        if ext == "csv":
            df = pd.read_csv(io.BytesIO(contents))
        else:
            df = pd.read_excel(io.BytesIO(contents))
    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Failed to parse {ext.upper()} file: {exc}",
        )

    if df.empty:
        raise HTTPException(status_code=400, detail="File contains no data rows.")

    # Normalize columns via aliases
    rename_map = {}
    for col in df.columns:
        norm = str(col).strip().lower().replace(" ", "_")
        if norm in COLUMN_ALIASES:
            rename_map[col] = COLUMN_ALIASES[norm]
    df = df.rename(columns=rename_map)

    if "name" not in df.columns:
        raise HTTPException(
            status_code=400,
            detail="Missing required column: 'name' (or 'full_name'). Found columns: "
            + ", ".join(map(str, df.columns)),
        )

    source_file = SourceFile(
        filename=filename,
        file_type=ext,
        lead_count=len(df),
        uploaded_by_id=uploaded_by_id,
        campaign_id=campaign_id,
    )
    db.add(source_file)
    db.flush()

    existing_emails = {
        e[0].lower()
        for e in db.query(Lead.email).filter(Lead.email.isnot(None)).all()
        if e[0]
    }
    seen_in_file = set()

    imported_count = 0
    duplicate_count = 0
    invalid_count = 0
    failed_count = 0
    errors: List[Dict[str, Any]] = []

    engine = SalesRuleEngine(db)

    for idx, row in df.iterrows():
        row_num = int(idx) + 2  # Account for 1-based indexing + header row
        try:
            name = _clean_str(row.get("name"))
            if not name:
                invalid_count += 1
                errors.append({"row": row_num, "reason": "Missing required 'name' field."})
                continue

            email = _clean_str(row.get("email"))
            if email:
                email_lower = email.lower()
                if not EMAIL_REGEX.match(email_lower):
                    invalid_count += 1
                    errors.append({"row": row_num, "reason": f"Invalid email format: '{email}'"})
                    continue
                if email_lower in existing_emails or email_lower in seen_in_file:
                    duplicate_count += 1
                    errors.append({"row": row_num, "reason": f"Duplicate email skipped: '{email_lower}'"})
                    continue
                seen_in_file.add(email_lower)
                email = email_lower

            company_size, size_err = _parse_int(row.get("company_size"))
            if size_err:
                invalid_count += 1
                errors.append({"row": row_num, "reason": f"company_size: {size_err}"})
                continue

            budget, budget_err = _parse_float(row.get("budget"))
            if budget_err:
                invalid_count += 1
                errors.append({"row": row_num, "reason": f"budget: {budget_err}"})
                continue

            deal_value, dv_err = _parse_float(row.get("deal_value"))
            if dv_err:
                deal_value = budget or 0.0

            company = _clean_str(row.get("company"))
            if not company and email and "@" in email:
                domain = email.split("@")[1]
                if domain not in ("gmail.com", "yahoo.com", "outlook.com", "hotmail.com"):
                    company = domain.split(".")[0].replace("-", " ").title()

            lead = Lead(
                source_id=source_file.id,
                campaign_id=campaign_id,
                assigned_to_id=assigned_to_id,
                name=name,
                email=email,
                phone=_clean_str(row.get("phone")),
                company=company,
                job_title=_clean_str(row.get("job_title")),
                company_size=company_size,
                industry=_clean_str(row.get("industry")),
                website=_clean_str(row.get("website")),
                location=_clean_str(row.get("location")),
                lead_source=_clean_str(row.get("lead_source")) or f"{ext.upper()} Import",
                budget=budget,
                deal_value=deal_value if deal_value is not None else (budget or 0.0),
                business_requirements=_clean_str(row.get("business_requirements")),
                pipeline_stage="New Lead",
            )
            db.add(lead)
            db.flush()

            engine.evaluate_lead(lead.id, include_ai_summary=False, persist_history=True)
            db.add(
                Interaction(
                    lead_id=lead.id,
                    user_id=uploaded_by_id,
                    interaction_type="system",
                    title="Lead Imported",
                    content=f"Imported from {filename} (row {row_num}). Initial score: {lead.score}/100 ({lead.status}).",
                )
            )
            imported_count += 1
        except Exception as exc:
            failed_count += 1
            errors.append({"row": row_num, "reason": f"Unexpected import error: {exc}"})

    source_file.imported_count = imported_count
    source_file.duplicate_count = duplicate_count
    source_file.invalid_count = invalid_count + failed_count
    db.commit()

    return {
        "source_file_id": source_file.id,
        "filename": filename,
        "total_records": len(df),
        "imported_records": imported_count,
        "duplicate_records": duplicate_count,
        "invalid_records": invalid_count,
        "failed_records": failed_count,
        "errors": errors[:50],
    }


def export_leads_bytes(leads: List[Lead], fmt: str = "csv") -> Tuple[bytes, str, str]:
    rows = [
        {
            "id": l.id,
            "name": l.name,
            "email": l.email or "",
            "phone": l.phone or "",
            "company": l.company or "",
            "job_title": l.job_title or "",
            "company_size": l.company_size if l.company_size is not None else "",
            "industry": l.industry or "",
            "website": l.website or "",
            "location": l.location or "",
            "lead_source": l.lead_source or "",
            "budget": l.budget if l.budget is not None else "",
            "score": l.score,
            "temperature": l.status,
            "qualification_status": l.qualification_status,
            "purchase_intent": l.purchase_intent,
            "priority": l.priority,
            "pipeline_stage": l.pipeline_stage,
            "deal_value": l.deal_value,
            "business_requirements": l.business_requirements or "",
            "created_at": l.created_at.isoformat() if l.created_at else "",
        }
        for l in leads
    ]
    df = pd.DataFrame(rows)
    buf = io.BytesIO()
    if fmt == "xlsx":
        df.to_excel(buf, index=False, engine="openpyxl")
        return (
            buf.getvalue(),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "leads_export.xlsx",
        )
    buf.write(df.to_csv(index=False).encode("utf-8"))
    return buf.getvalue(), "text/csv", "leads_export.csv"
