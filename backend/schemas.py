from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field


# ============================================================
# AUTH & USERS
# ============================================================
class UserRegister(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(..., min_length=6, max_length=128)
    role: str = Field(default="sales_rep", pattern="^(admin|sales_rep)$")
    job_title: Optional[str] = None
    phone: Optional[str] = None


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserUpdate(BaseModel):
    full_name: Optional[str] = Field(None, min_length=2, max_length=150)
    job_title: Optional[str] = None
    phone: Optional[str] = None
    role: Optional[str] = Field(None, pattern="^(admin|sales_rep)$")
    is_active: Optional[bool] = None


class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=6, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str
    role: str
    is_active: bool
    job_title: Optional[str] = None
    phone: Optional[str] = None
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ============================================================
# LEADS & CUSTOMERS
# ============================================================
class LeadBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    email: Optional[str] = None
    phone: Optional[str] = None
    company: Optional[str] = None
    job_title: Optional[str] = None
    company_size: Optional[int] = Field(None, ge=0)
    industry: Optional[str] = None
    website: Optional[str] = None
    location: Optional[str] = None
    lead_source: Optional[str] = "Manual"
    budget: Optional[float] = Field(None, ge=0)
    business_requirements: Optional[str] = None
    assigned_to_id: Optional[int] = None
    campaign_id: Optional[int] = None
    pipeline_stage: Optional[str] = "New Lead"
    deal_value: Optional[float] = Field(0.0, ge=0)
    expected_close_date: Optional[datetime] = None


class LeadCreate(LeadBase):
    pass


class LeadUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    email: Optional[str] = None
    phone: Optional[str] = None
    company: Optional[str] = None
    job_title: Optional[str] = None
    company_size: Optional[int] = Field(None, ge=0)
    industry: Optional[str] = None
    website: Optional[str] = None
    location: Optional[str] = None
    lead_source: Optional[str] = None
    budget: Optional[float] = Field(None, ge=0)
    business_requirements: Optional[str] = None
    assigned_to_id: Optional[int] = None
    campaign_id: Optional[int] = None
    pipeline_stage: Optional[str] = None
    deal_value: Optional[float] = Field(None, ge=0)
    expected_close_date: Optional[datetime] = None
    won_reason: Optional[str] = None
    lost_reason: Optional[str] = None
    opted_out: Optional[bool] = None


class LeadOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    source_id: Optional[int] = None
    campaign_id: Optional[int] = None
    assigned_to_id: Optional[int] = None
    assigned_to_name: Optional[str] = None
    name: str
    email: Optional[str] = None
    phone: Optional[str] = None
    company: Optional[str] = None
    job_title: Optional[str] = None
    company_size: Optional[int] = None
    industry: Optional[str] = None
    website: Optional[str] = None
    location: Optional[str] = None
    lead_source: Optional[str] = None
    budget: Optional[float] = None
    business_requirements: Optional[str] = None
    score: int
    status: str
    qualification_status: str
    purchase_intent: str
    priority: str
    ai_summary: Optional[str] = None
    recommended_action: Optional[str] = None
    pipeline_stage: str
    deal_value: float
    expected_close_date: Optional[datetime] = None
    won_reason: Optional[str] = None
    lost_reason: Optional[str] = None
    opted_out: bool
    created_at: datetime
    updated_at: datetime


class PaginatedLeads(BaseModel):
    items: List[LeadOut]
    total: int
    page: int
    page_size: int
    total_pages: int


class BulkLeadAction(BaseModel):
    lead_ids: List[int] = Field(..., min_length=1)
    action: str = Field(..., pattern="^(delete|assign|stage|rescore|campaign)$")
    assigned_to_id: Optional[int] = None
    pipeline_stage: Optional[str] = None
    campaign_id: Optional[int] = None


class ImportSummary(BaseModel):
    source_file_id: int
    filename: str
    total_records: int
    imported_records: int
    duplicate_records: int
    invalid_records: int
    failed_records: int
    errors: List[Dict[str, Any]] = []


class NoteCreate(BaseModel):
    title: str = Field(default="Sales Note", max_length=255)
    content: str = Field(..., min_length=1)
    interaction_type: str = Field(default="note")


class InteractionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    lead_id: int
    user_id: Optional[int] = None
    interaction_type: str
    title: str
    content: Optional[str] = None
    metadata_json: Dict[str, Any] = {}
    created_at: datetime


# ============================================================
# SCORING & RULES
# ============================================================
class RuleCreate(BaseModel):
    name: Optional[str] = None
    condition_field: str = Field(..., min_length=1, max_length=100)
    operator: str = Field(
        default="equals",
        pattern="^(equals|contains|gte|lte|gt|lt|in|not_empty)$",
    )
    condition_value: str
    score_change: int = Field(..., ge=-100, le=100)
    weight: float = Field(default=1.0, ge=0.1, le=5.0)
    explanation: str = Field(..., min_length=1, max_length=500)
    is_active: bool = True


class RuleUpdate(BaseModel):
    name: Optional[str] = None
    condition_field: Optional[str] = None
    operator: Optional[str] = Field(
        None,
        pattern="^(equals|contains|gte|lte|gt|lt|in|not_empty)$",
    )
    condition_value: Optional[str] = None
    score_change: Optional[int] = Field(None, ge=-100, le=100)
    weight: Optional[float] = Field(None, ge=0.1, le=5.0)
    explanation: Optional[str] = None
    is_active: Optional[bool] = None


class RuleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: Optional[str] = None
    condition_field: str
    operator: str
    condition_value: str
    score_change: int
    weight: float
    explanation: str
    is_active: bool
    created_at: datetime


class ScoreDetailOut(BaseModel):
    lead_id: int
    lead_name: str
    total_score: int
    temperature: str
    qualification_status: str
    purchase_intent: str
    customer_fit: str
    estimated_value: float
    priority: str
    positive_factors: List[Dict[str, Any]]
    negative_factors: List[Dict[str, Any]]
    recommended_action: str
    ai_summary: Optional[str] = None
    scoring_method: str = "rules"
    evaluated_at: datetime


# ============================================================
# BUSINESS KNOWLEDGE & RAG
# ============================================================
class BusinessKnowledgeUpdate(BaseModel):
    company_name: Optional[str] = None
    niche: Optional[str] = None
    services: Optional[str] = None
    pricing_plans: Optional[str] = None
    faqs: Optional[str] = None
    objections: Optional[str] = None
    value_proposition: Optional[str] = None
    target_icp: Optional[str] = None
    tone_guidelines: Optional[str] = None


class BusinessKnowledgeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    company_name: Optional[str] = None
    niche: Optional[str] = None
    services: Optional[str] = None
    pricing_plans: Optional[str] = None
    faqs: Optional[str] = None
    objections: Optional[str] = None
    value_proposition: Optional[str] = None
    target_icp: Optional[str] = None
    tone_guidelines: Optional[str] = None
    updated_at: datetime


class KnowledgeQueryRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=1500)
    top_k: int = Field(default=4, ge=1, le=10)
    category: Optional[str] = None


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    original_filename: str
    file_type: str
    category: str
    file_size: int
    chunk_count: int
    status: str
    error_message: Optional[str] = None
    created_at: datetime


# ============================================================
# OUTREACH
# ============================================================
class OutreachGenerateRequest(BaseModel):
    lead_id: int
    channel: str = Field(
        default="cold_email",
        pattern="^(cold_email|follow_up_email|linkedin|whatsapp|meeting_request|product_intro|service_recommendation|re_engagement|sales_proposal)$",
    )
    tone: str = Field(
        default="professional",
        pattern="^(professional|friendly|persuasive|formal|conversational)$",
    )
    length: str = Field(default="medium", pattern="^(short|medium|detailed)$")
    variations: int = Field(default=2, ge=1, le=3)
    custom_instructions: Optional[str] = None


class OutreachSaveRequest(BaseModel):
    lead_id: int
    channel: str = "cold_email"
    tone: str = "professional"
    length: str = "medium"
    subject: Optional[str] = None
    content: str = Field(..., min_length=1)
    cta: Optional[str] = None
    status: str = Field(default="saved", pattern="^(draft|saved|approved|sent)$")


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    lead_id: int
    user_id: Optional[int] = None
    sender: str
    channel: str
    tone: str
    length: str
    subject: Optional[str] = None
    content: str
    cta: Optional[str] = None
    status: str
    delivery_metadata: Dict[str, Any] = {}
    timestamp: datetime


# ============================================================
# COPILOT
# ============================================================
class CopilotChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=3000)
    conversation_id: Optional[int] = None
    lead_id: Optional[int] = None


# ============================================================
# PIPELINE & CAMPAIGNS
# ============================================================
class PipelineStageMoveRequest(BaseModel):
    to_stage: str
    deal_value: Optional[float] = Field(None, ge=0)
    expected_close_date: Optional[datetime] = None
    reason: Optional[str] = None


class CampaignCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    description: Optional[str] = None
    channel: str = "Email"
    status: str = Field(default="active", pattern="^(draft|active|paused|completed)$")
    target_audience: Optional[str] = None
    budget: float = Field(default=0.0, ge=0)
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None


class CampaignUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    channel: Optional[str] = None
    status: Optional[str] = Field(None, pattern="^(draft|active|paused|completed)$")
    target_audience: Optional[str] = None
    budget: Optional[float] = Field(None, ge=0)
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None


# ============================================================
# ACTIVITIES & FOLLOW-UP SEQUENCES
# ============================================================
class ActivityCreate(BaseModel):
    lead_id: int
    activity_type: str = Field(default="follow_up")
    channel: str = Field(default="email")
    title: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    draft_message: Optional[str] = None
    due_date: datetime
    requires_approval: bool = True
    assigned_to_id: Optional[int] = None


class ActivityUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    draft_message: Optional[str] = None
    due_date: Optional[datetime] = None
    status: Optional[str] = Field(None, pattern="^(pending|approved|sent|completed|cancelled)$")
    customer_responded: Optional[bool] = None
    response_notes: Optional[str] = None


class SequenceStep(BaseModel):
    day_offset: int = Field(..., ge=0, le=90)
    channel: str = "email"
    title: str
    template_prompt: str


class SequenceCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    description: Optional[str] = None
    steps: List[SequenceStep] = Field(..., min_length=1)


class SequenceEnrollRequest(BaseModel):
    lead_id: int
    start_date: Optional[datetime] = None


# ============================================================
# INTEGRATIONS
# ============================================================
class IntegrationConfigureRequest(BaseModel):
    provider: str = Field(..., pattern="^(gmail|outlook|google_calendar|smtp)$")
    account_email: Optional[str] = None
    mode: str = Field(default="sandbox", pattern="^(sandbox|live)$")
    credentials: Dict[str, Any] = {}
    settings: Dict[str, Any] = {}


class SendEmailRequest(BaseModel):
    lead_id: int
    subject: str = Field(..., min_length=1, max_length=300)
    body: str = Field(..., min_length=1)
    provider: str = Field(default="smtp", pattern="^(gmail|outlook|smtp)$")
    approved: bool = Field(default=False)
