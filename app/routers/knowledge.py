from typing import List, Optional
from fastapi import APIRouter, Body, Depends, File, Form, HTTPException, Request, UploadFile, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user, log_audit, require_admin
from app.services.rag_service import RAGService
from database import get_db
from models import BusinessKnowledge, Document, User
from schemas import (
    BusinessKnowledgeOut,
    BusinessKnowledgeUpdate,
    DocumentOut,
    KnowledgeQueryRequest,
)

router = APIRouter(tags=["Knowledge Base & RAG Assistant"])


# ============================================================
# BUSINESS PROFILE
# ============================================================
@router.get("/api/business-profile", response_model=BusinessKnowledgeOut)
def get_business_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    bk = db.query(BusinessKnowledge).first()
    if not bk:
        bk = BusinessKnowledge(company_name="NexLead AI")
        db.add(bk)
        db.commit()
        db.refresh(bk)
    return BusinessKnowledgeOut.model_validate(bk)


@router.put("/api/business-profile", response_model=BusinessKnowledgeOut)
def update_business_profile(
    request: Request,
    payload: BusinessKnowledgeUpdate,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    bk = db.query(BusinessKnowledge).first()
    if not bk:
        bk = BusinessKnowledge()
        db.add(bk)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(bk, k, v)
    db.commit()
    db.refresh(bk)
    log_audit(
        db,
        action="business_profile.update",
        resource_type="business_knowledge",
        resource_id=str(bk.id),
        user_id=admin.id,
        request=request,
    )
    return BusinessKnowledgeOut.model_validate(bk)


# ============================================================
# RAG KNOWLEDGE BASE & DOCUMENTS
# ============================================================
@router.post("/api/knowledge/upload", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_knowledge_document(
    request: Request,
    file: UploadFile = File(...),
    category: str = Form("general"),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    svc = RAGService(db)
    doc = await svc.ingest_document(file=file, category=category, uploaded_by_id=admin.id)
    log_audit(
        db,
        action="knowledge.upload",
        resource_type="document",
        resource_id=str(doc.id),
        user_id=admin.id,
        details={"filename": doc.original_filename, "chunks": doc.chunk_count},
        request=request,
    )
    return DocumentOut.model_validate(doc)


@router.post("/api/knowledge/text", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
def add_knowledge_text(
    title: str = Body(...),
    content: str = Body(...),
    category: str = Body("faq"),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    doc = RAGService(db).ingest_raw_text(
        title=title,
        text=content,
        category=category,
        uploaded_by_id=admin.id,
    )
    return DocumentOut.model_validate(doc)


@router.get("/api/knowledge/documents", response_model=List[DocumentOut])
def list_knowledge_documents(
    category: Optional[str] = None,
    search: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Document)
    if category:
        q = q.filter(Document.category == category)
    if search:
        q = q.filter(Document.original_filename.ilike(f"%{search}%"))
    docs = q.order_by(Document.created_at.desc()).all()
    return [DocumentOut.model_validate(d) for d in docs]


@router.delete("/api/knowledge/documents/{doc_id}")
def delete_knowledge_document(
    doc_id: int,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    if not RAGService(db).delete_document(doc_id):
        raise HTTPException(status_code=404, detail="Document not found")
    return {"status": "ok", "deleted_id": doc_id}


@router.post("/api/knowledge/reindex")
def reindex_knowledge_base(
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return RAGService(db).reindex_all()


@router.get("/api/knowledge/stats")
def knowledge_stats(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return RAGService(db).get_stats()


@router.post("/api/knowledge/query")
def query_knowledge_assistant(
    payload: KnowledgeQueryRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return RAGService(db).answer_question(
        question=payload.question,
        top_k=payload.top_k,
        category=payload.category,
    )
