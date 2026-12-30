import datetime
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from database import Base


def utcnow():
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(150), nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(50), default="sales_rep", nullable=False, index=True)  # admin | sales_rep
    is_active = Column(Boolean, default=True, nullable=False)
    job_title = Column(String(120), nullable=True)
    phone = Column(String(50), nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    assigned_leads = relationship("Lead", back_populates="assigned_to", foreign_keys="Lead.assigned_to_id")
    notifications = relationship("Notification", back_populates="user", cascade="all, delete-orphan")


class Campaign(Base):
    __tablename__ = "campaigns"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False, index=True)
    description = Column(Text, nullable=True)
    channel = Column(String(80), default="Email", nullable=False)
    status = Column(String(50), default="active", nullable=False, index=True)  # draft, active, paused, completed
    target_audience = Column(String(255), nullable=True)
    budget = Column(Float, default=0.0)
    start_date = Column(DateTime, nullable=True)
    end_date = Column(DateTime, nullable=True)
    created_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    leads = relationship("Lead", back_populates="campaign")


class SourceFile(Base):
    __tablename__ = "source_files"

    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String(255), nullable=False)
    file_type = Column(String(20), default="csv")
    upload_date = Column(DateTime, default=utcnow, nullable=False)
    lead_count = Column(Integer, default=0)
    imported_count = Column(Integer, default=0)
    duplicate_count = Column(Integer, default=0)
    invalid_count = Column(Integer, default=0)
    uploaded_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    campaign_id = Column(Integer, ForeignKey("campaigns.id", ondelete="SET NULL"), nullable=True)

    leads = relationship("Lead", back_populates="source", cascade="all, delete-orphan")


class PipelineStage(Base):
    __tablename__ = "pipeline_stages"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False, index=True)
    order_index = Column(Integer, nullable=False, default=0)
    color = Column(String(30), default="#6366f1")
    is_closed_won = Column(Boolean, default=False)
    is_closed_lost = Column(Boolean, default=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)


class Lead(Base):
    __tablename__ = "leads"

    id = Column(Integer, primary_key=True, index=True)
    source_id = Column(Integer, ForeignKey("source_files.id", ondelete="SET NULL"), nullable=True, index=True)
    campaign_id = Column(Integer, ForeignKey("campaigns.id", ondelete="SET NULL"), nullable=True, index=True)
    assigned_to_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)

    # Core contact fields (preserving existing schema compatibility)
    name = Column(String(200), nullable=False, index=True)
    email = Column(String(255), nullable=True, index=True)
    phone = Column(String(60), nullable=True)
    company = Column(String(200), nullable=True, index=True)
    job_title = Column(String(200), nullable=True, index=True)
    company_size = Column(Integer, nullable=True)
    industry = Column(String(150), nullable=True, index=True)
    website = Column(String(255), nullable=True)
    location = Column(String(200), nullable=True)
    lead_source = Column(String(120), default="CSV Import", index=True)
    budget = Column(Float, nullable=True)
    business_requirements = Column(Text, nullable=True)

    # Scoring & Intelligence fields
    score = Column(Integer, default=0, nullable=False, index=True)
    status = Column(String(30), default="Cold", nullable=False, index=True)  # Hot | Warm | Cold (temperature)
    qualification_status = Column(String(50), default="Unqualified", nullable=False)
    purchase_intent = Column(String(30), default="Low", nullable=False)
    priority = Column(String(30), default="Low", nullable=False)
    ai_summary = Column(Text, nullable=True)
    recommended_action = Column(Text, nullable=True)

    # Pipeline & Deal fields
    pipeline_stage = Column(String(80), default="New Lead", nullable=False, index=True)
    deal_value = Column(Float, default=0.0, nullable=False)
    expected_close_date = Column(DateTime, nullable=True)
    won_reason = Column(Text, nullable=True)
    lost_reason = Column(Text, nullable=True)

    # Compliance
    opted_out = Column(Boolean, default=False, nullable=False)

    created_at = Column(DateTime, default=utcnow, nullable=False, index=True)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    source = relationship("SourceFile", back_populates="leads")
    campaign = relationship("Campaign", back_populates="leads")
    assigned_to = relationship("User", back_populates="assigned_leads", foreign_keys=[assigned_to_id])
    score_history = relationship("LeadScore", back_populates="lead", cascade="all, delete-orphan")
    messages = relationship("Message", back_populates="lead", cascade="all, delete-orphan")
    interactions = relationship("Interaction", back_populates="lead", cascade="all, delete-orphan")
    pipeline_history = relationship("PipelineHistory", back_populates="lead", cascade="all, delete-orphan")
    activities = relationship("Activity", back_populates="lead", cascade="all, delete-orphan")
    predictions = relationship("Prediction", back_populates="lead", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_leads_score_status", "score", "status"),
        Index("ix_leads_stage_assigned", "pipeline_stage", "assigned_to_id"),
    )


class LeadScore(Base):
    __tablename__ = "lead_scores"

    id = Column(Integer, primary_key=True, index=True)
    lead_id = Column(Integer, ForeignKey("leads.id", ondelete="CASCADE"), nullable=False, index=True)
    total_score = Column(Integer, nullable=False)
    temperature = Column(String(30), nullable=False)
    qualification_status = Column(String(50), nullable=False)
    purchase_intent = Column(String(30), nullable=False)
    customer_fit = Column(String(30), nullable=False)
    estimated_value = Column(Float, default=0.0)
    priority = Column(String(30), nullable=False)
    positive_factors = Column(JSON, default=list)
    negative_factors = Column(JSON, default=list)
    recommended_action = Column(Text, nullable=True)
    ai_summary = Column(Text, nullable=True)
    scoring_method = Column(String(40), default="rules")
    evaluated_at = Column(DateTime, default=utcnow, nullable=False, index=True)

    lead = relationship("Lead", back_populates="score_history")


class BusinessKnowledge(Base):
    __tablename__ = "business_knowledge"

    id = Column(Integer, primary_key=True, index=True)
    company_name = Column(String(200), default="NexLead AI")
    niche = Column(String(255), nullable=True)
    services = Column(Text, nullable=True)
    pricing_plans = Column(Text, nullable=True)
    faqs = Column(Text, nullable=True)
    objections = Column(Text, nullable=True)
    value_proposition = Column(Text, nullable=True)
    target_icp = Column(Text, nullable=True)
    tone_guidelines = Column(Text, nullable=True)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


class Rule(Base):
    __tablename__ = "rules"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(150), nullable=True)
    condition_field = Column(String(100), nullable=False, index=True)
    operator = Column(String(30), default="equals", nullable=False)  # equals, contains, gte, lte, gt, lt, in, not_empty
    condition_value = Column(String(255), nullable=False)
    score_change = Column(Integer, nullable=False)
    weight = Column(Float, default=1.0, nullable=False)
    explanation = Column(String(500), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


class Message(Base):
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, index=True)
    lead_id = Column(Integer, ForeignKey("leads.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    sender = Column(String(50), default="AI", nullable=False)
    channel = Column(String(50), default="cold_email", nullable=False)
    tone = Column(String(50), default="professional", nullable=False)
    length = Column(String(30), default="medium", nullable=False)
    subject = Column(String(300), nullable=True)
    content = Column(Text, nullable=False)
    cta = Column(String(300), nullable=True)
    status = Column(String(40), default="saved", nullable=False)  # draft, saved, approved, sent, failed
    delivery_metadata = Column(JSON, default=dict)
    timestamp = Column(DateTime, default=utcnow, nullable=False, index=True)

    lead = relationship("Lead", back_populates="messages")


class Interaction(Base):
    __tablename__ = "interactions"

    id = Column(Integer, primary_key=True, index=True)
    lead_id = Column(Integer, ForeignKey("leads.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    interaction_type = Column(String(50), nullable=False, index=True)  # note, call, email, meeting, stage_change, score_update, outreach, system
    title = Column(String(255), nullable=False)
    content = Column(Text, nullable=True)
    metadata_json = Column(JSON, default=dict)
    created_at = Column(DateTime, default=utcnow, nullable=False, index=True)

    lead = relationship("Lead", back_populates="interactions")


class PipelineHistory(Base):
    __tablename__ = "pipeline_history"

    id = Column(Integer, primary_key=True, index=True)
    lead_id = Column(Integer, ForeignKey("leads.id", ondelete="CASCADE"), nullable=False, index=True)
    from_stage = Column(String(80), nullable=True)
    to_stage = Column(String(80), nullable=False)
    changed_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    deal_value = Column(Float, default=0.0)
    reason = Column(Text, nullable=True)
    changed_at = Column(DateTime, default=utcnow, nullable=False, index=True)

    lead = relationship("Lead", back_populates="pipeline_history")


class FollowUpSequence(Base):
    __tablename__ = "followup_sequences"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    steps_json = Column(JSON, default=list)
    is_active = Column(Boolean, default=True, nullable=False)
    created_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


class Activity(Base):
    __tablename__ = "activities"

    id = Column(Integer, primary_key=True, index=True)
    lead_id = Column(Integer, ForeignKey("leads.id", ondelete="CASCADE"), nullable=False, index=True)
    assigned_to_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    sequence_id = Column(Integer, ForeignKey("followup_sequences.id", ondelete="SET NULL"), nullable=True)
    activity_type = Column(String(50), default="follow_up", nullable=False)
    channel = Column(String(50), default="email", nullable=False)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    draft_message = Column(Text, nullable=True)
    due_date = Column(DateTime, nullable=False, index=True)
    status = Column(String(40), default="pending", nullable=False, index=True)  # pending, approved, sent, completed, cancelled
    requires_approval = Column(Boolean, default=True, nullable=False)
    approved_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    approved_at = Column(DateTime, nullable=True)
    customer_responded = Column(Boolean, default=False, nullable=False)
    response_notes = Column(Text, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    lead = relationship("Lead", back_populates="activities")


class Document(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String(255), nullable=False)
    original_filename = Column(String(255), nullable=False)
    file_type = Column(String(30), nullable=False)
    category = Column(String(80), default="general", nullable=False, index=True)
    file_size = Column(Integer, default=0)
    content_text = Column(Text, nullable=True)
    chunk_count = Column(Integer, default=0)
    status = Column(String(40), default="indexed", nullable=False)
    error_message = Column(Text, nullable=True)
    uploaded_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    chunks = relationship("DocumentChunk", back_populates="document", cascade="all, delete-orphan")


class DocumentChunk(Base):
    __tablename__ = "document_chunks"

    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    chunk_index = Column(Integer, nullable=False)
    content = Column(Text, nullable=False)
    token_count = Column(Integer, default=0)
    embedding_json = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    document = relationship("Document", back_populates="chunks")


class CopilotConversation(Base):
    __tablename__ = "copilot_conversations"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(255), default="New Sales Copilot Session", nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    messages = relationship("CopilotMessage", back_populates="conversation", cascade="all, delete-orphan")


class CopilotMessage(Base):
    __tablename__ = "copilot_messages"

    id = Column(Integer, primary_key=True, index=True)
    conversation_id = Column(Integer, ForeignKey("copilot_conversations.id", ondelete="CASCADE"), nullable=False, index=True)
    role = Column(String(30), nullable=False)  # user | assistant
    content = Column(Text, nullable=False)
    tool_calls_json = Column(JSON, default=list)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    conversation = relationship("CopilotConversation", back_populates="messages")


class Prediction(Base):
    __tablename__ = "predictions"

    id = Column(Integer, primary_key=True, index=True)
    lead_id = Column(Integer, ForeignKey("leads.id", ondelete="CASCADE"), nullable=False, index=True)
    model_name = Column(String(100), nullable=False)
    model_version = Column(String(50), default="v1")
    conversion_probability = Column(Float, nullable=False)
    confidence_level = Column(String(40), nullable=False)
    calibration_score = Column(Float, nullable=True)
    contributing_features = Column(JSON, default=list)
    recommended_action = Column(Text, nullable=True)
    is_fallback_rule_based = Column(Boolean, default=False, nullable=False)
    predicted_at = Column(DateTime, default=utcnow, nullable=False, index=True)

    lead = relationship("Lead", back_populates="predictions")


class MLModelRun(Base):
    __tablename__ = "ml_model_runs"

    id = Column(Integer, primary_key=True, index=True)
    model_name = Column(String(100), nullable=False)
    sample_count = Column(Integer, nullable=False)
    positive_count = Column(Integer, nullable=False)
    negative_count = Column(Integer, nullable=False)
    accuracy = Column(Float, nullable=True)
    precision = Column(Float, nullable=True)
    recall = Column(Float, nullable=True)
    f1_score = Column(Float, nullable=True)
    roc_auc = Column(Float, nullable=True)
    brier_score = Column(Float, nullable=True)
    feature_importances = Column(JSON, default=list)
    is_active = Column(Boolean, default=False, nullable=False)
    artifact_path = Column(String(255), nullable=True)
    trained_at = Column(DateTime, default=utcnow, nullable=False)


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    message = Column(Text, nullable=False)
    category = Column(String(50), default="system", nullable=False)
    is_read = Column(Boolean, default=False, nullable=False, index=True)
    link = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False, index=True)

    user = relationship("User", back_populates="notifications")


class Integration(Base):
    __tablename__ = "integrations"

    id = Column(Integer, primary_key=True, index=True)
    provider = Column(String(60), unique=True, nullable=False, index=True)  # gmail, outlook, google_calendar, smtp
    display_name = Column(String(120), nullable=False)
    status = Column(String(40), default="disconnected", nullable=False)  # disconnected, configured, connected, sandbox, error
    account_email = Column(String(255), nullable=True)
    encrypted_config = Column(Text, nullable=True)
    settings_json = Column(JSON, default=dict)
    last_error = Column(Text, nullable=True)
    last_synced_at = Column(DateTime, nullable=True)
    created_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    action = Column(String(120), nullable=False, index=True)
    resource_type = Column(String(80), nullable=False)
    resource_id = Column(String(80), nullable=True)
    details_json = Column(JSON, default=dict)
    ip_address = Column(String(60), nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False, index=True)
