import io
import json
import logging
import os
import re
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from fastapi import HTTPException, UploadFile
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sqlalchemy.orm import Session

from app.core.config import settings
from app.services.llm_service import llm_service
from models import BusinessKnowledge, Document, DocumentChunk

logger = logging.getLogger(__name__)

# Lazy-loaded embedding model & FAISS index cache
_ST_MODEL = None
_ST_LOAD_ATTEMPTED = False


def _get_sentence_transformer():
    global _ST_MODEL, _ST_LOAD_ATTEMPTED
    if _ST_LOAD_ATTEMPTED:
        return _ST_MODEL
    _ST_LOAD_ATTEMPTED = True
    try:
        from sentence_transformers import SentenceTransformer

        # Load locally cached model or download if internet permits
        _ST_MODEL = SentenceTransformer(settings.EMBEDDING_MODEL)
        logger.info("Loaded SentenceTransformer model: %s", settings.EMBEDDING_MODEL)
    except Exception as exc:
        logger.warning(
            "SentenceTransformer unavailable (%s); falling back to TF-IDF semantic retrieval.",
            exc,
        )
        _ST_MODEL = None
    return _ST_MODEL


def extract_text_from_bytes(filename: str, data: bytes) -> Tuple[str, str]:
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ("pdf", "docx", "txt", "md"):
        raise HTTPException(
            status_code=400,
            detail="Unsupported document format. Supported formats: PDF, DOCX, TXT, MD.",
        )

    try:
        if ext in ("txt", "md"):
            text = data.decode("utf-8", errors="replace")
        elif ext == "pdf":
            from pypdf import PdfReader

            reader = PdfReader(io.BytesIO(data))
            pages = [p.extract_text() or "" for p in reader.pages]
            text = "\n\n".join(pages)
        elif ext == "docx":
            from docx import Document as DocxDocument

            doc = DocxDocument(io.BytesIO(data))
            paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
            text = "\n\n".join(paragraphs)
        else:
            text = ""
    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Failed to extract text from {filename}: {exc}",
        )

    cleaned = clean_text(text)
    if not cleaned:
        raise HTTPException(
            status_code=400,
            detail="Document contains no extractable text.",
        )
    return cleaned, ext


def clean_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def chunk_text(text: str, chunk_size: int = None, overlap: int = None) -> List[str]:
    size = chunk_size or settings.RAG_CHUNK_SIZE
    ov = overlap or settings.RAG_CHUNK_OVERLAP
    try:
        from langchain_text_splitters import RecursiveCharacterTextSplitter

        splitter = RecursiveCharacterTextSplitter(
            chunk_size=size,
            chunk_overlap=ov,
            separators=["\n\n", "\n", ". ", " ", ""],
        )
        chunks = [c.strip() for c in splitter.split_text(text) if c.strip()]
        if chunks:
            return chunks
    except Exception:
        pass

    # Deterministic fallback chunker
    chunks = []
    start = 0
    while start < len(text):
        end = min(len(text), start + size)
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(text):
            break
        start = max(0, end - ov)
    return chunks


class RAGService:
    """Complete Retrieval-Augmented Generation pipeline with FAISS + Sentence Transformers
    (and automatic TF-IDF fallback if offline)."""

    def __init__(self, db: Session):
        self.db = db

    def _encode_texts(self, texts: List[str]) -> Optional[np.ndarray]:
        model = _get_sentence_transformer()
        if model is None or not texts:
            return None
        try:
            vecs = model.encode(texts, normalize_embeddings=True)
            return np.asarray(vecs, dtype=np.float32)
        except Exception as exc:
            logger.warning("Embedding encode failed: %s", exc)
            return None

    def _rebuild_faiss_index(self) -> Dict[str, Any]:
        """Rebuild and persist FAISS index from all indexed DocumentChunk embeddings."""
        chunks = (
            self.db.query(DocumentChunk)
            .filter(DocumentChunk.embedding_json.isnot(None))
            .order_by(DocumentChunk.id.asc())
            .all()
        )
        index_path = os.path.join(settings.vector_store_dir, "knowledge.faiss")
        meta_path = os.path.join(settings.vector_store_dir, "chunk_ids.json")

        if not chunks:
            for p in (index_path, meta_path):
                if os.path.exists(p):
                    os.remove(p)
            return {"indexed_vectors": 0, "engine": "empty"}

        try:
            import faiss

            vectors = [json.loads(c.embedding_json) for c in chunks]
            arr = np.asarray(vectors, dtype=np.float32)
            dim = arr.shape[1]
            index = faiss.IndexFlatIP(dim)
            index.add(arr)
            faiss.write_index(index, index_path)
            with open(meta_path, "w", encoding="utf-8") as f:
                json.dump([c.id for c in chunks], f)
            return {"indexed_vectors": len(chunks), "dimension": dim, "engine": "faiss"}
        except Exception as exc:
            logger.warning("FAISS index rebuild skipped: %s", exc)
            return {"indexed_vectors": 0, "engine": "tfidf_fallback", "error": str(exc)}

    async def ingest_document(
        self,
        file: UploadFile,
        category: str = "general",
        uploaded_by_id: Optional[int] = None,
    ) -> Document:
        filename = file.filename or "document.txt"
        data = await file.read()
        if not data:
            raise HTTPException(status_code=400, detail="Uploaded document is empty.")
        if len(data) > settings.max_upload_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"Document exceeds {settings.MAX_UPLOAD_SIZE_MB} MB limit.",
            )

        cleaned_text, ext = extract_text_from_bytes(filename, data)
        chunks = chunk_text(cleaned_text)

        safe_name = re.sub(r"[^a-zA-Z0-9._-]", "_", filename)
        doc = Document(
            filename=safe_name,
            original_filename=filename,
            file_type=ext,
            category=category,
            file_size=len(data),
            content_text=cleaned_text,
            chunk_count=len(chunks),
            status="indexed",
            uploaded_by_id=uploaded_by_id,
        )
        self.db.add(doc)
        self.db.flush()

        embeddings = self._encode_texts(chunks)
        for idx, chunk_str in enumerate(chunks):
            emb_json = json.dumps(embeddings[idx].tolist()) if embeddings is not None else None
            self.db.add(
                DocumentChunk(
                    document_id=doc.id,
                    chunk_index=idx,
                    content=chunk_str,
                    token_count=len(chunk_str.split()),
                    embedding_json=emb_json,
                )
            )

        self.db.commit()
        self.db.refresh(doc)
        self._rebuild_faiss_index()
        return doc

    def ingest_raw_text(
        self,
        title: str,
        text: str,
        category: str = "faq",
        uploaded_by_id: Optional[int] = None,
    ) -> Document:
        cleaned = clean_text(text)
        if not cleaned:
            raise HTTPException(status_code=400, detail="Content cannot be empty.")
        chunks = chunk_text(cleaned)
        safe_name = re.sub(r"[^a-zA-Z0-9._-]", "_", title) + ".txt"

        doc = Document(
            filename=safe_name,
            original_filename=title,
            file_type="txt",
            category=category,
            file_size=len(cleaned.encode("utf-8")),
            content_text=cleaned,
            chunk_count=len(chunks),
            status="indexed",
            uploaded_by_id=uploaded_by_id,
        )
        self.db.add(doc)
        self.db.flush()

        embeddings = self._encode_texts(chunks)
        for idx, chunk_str in enumerate(chunks):
            emb_json = json.dumps(embeddings[idx].tolist()) if embeddings is not None else None
            self.db.add(
                DocumentChunk(
                    document_id=doc.id,
                    chunk_index=idx,
                    content=chunk_str,
                    token_count=len(chunk_str.split()),
                    embedding_json=emb_json,
                )
            )
        self.db.commit()
        self.db.refresh(doc)
        self._rebuild_faiss_index()
        return doc

    def reindex_all(self) -> Dict[str, Any]:
        docs = self.db.query(Document).all()
        total_chunks = 0
        for doc in docs:
            self.db.query(DocumentChunk).filter(DocumentChunk.document_id == doc.id).delete()
            if not doc.content_text:
                doc.chunk_count = 0
                doc.status = "failed"
                continue
            chunks = chunk_text(doc.content_text)
            embeddings = self._encode_texts(chunks)
            for idx, chunk_str in enumerate(chunks):
                emb_json = json.dumps(embeddings[idx].tolist()) if embeddings is not None else None
                self.db.add(
                    DocumentChunk(
                        document_id=doc.id,
                        chunk_index=idx,
                        content=chunk_str,
                        token_count=len(chunk_str.split()),
                        embedding_json=emb_json,
                    )
                )
            doc.chunk_count = len(chunks)
            doc.status = "indexed"
            total_chunks += len(chunks)
        self.db.commit()
        faiss_info = self._rebuild_faiss_index()
        return {"documents_reindexed": len(docs), "total_chunks": total_chunks, **faiss_info}

    def delete_document(self, doc_id: int) -> bool:
        doc = self.db.query(Document).filter(Document.id == doc_id).first()
        if not doc:
            return False
        self.db.delete(doc)
        self.db.commit()
        self._rebuild_faiss_index()
        return True

    def retrieve(
        self,
        query: str,
        top_k: int = 4,
        category: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Retrieve relevant document chunks + structured BusinessKnowledge entries."""
        q = self.db.query(DocumentChunk).join(Document, DocumentChunk.document_id == Document.id)
        if category:
            q = q.filter(Document.category == category)
        chunks = q.all()

        # Also include BusinessKnowledge as virtual searchable items if present
        candidates: List[Dict[str, Any]] = []
        for c in chunks:
            candidates.append(
                {
                    "chunk_id": c.id,
                    "document_id": c.document_id,
                    "source": c.document.original_filename,
                    "category": c.document.category,
                    "chunk_index": c.chunk_index,
                    "content": c.content,
                    "embedding_json": c.embedding_json,
                }
            )

        bk = self.db.query(BusinessKnowledge).first()
        if bk and not category:
            bk_sections = [
                ("Business Profile - Services", bk.services),
                ("Business Profile - Pricing", bk.pricing_plans),
                ("Business Profile - FAQs", bk.faqs),
                ("Business Profile - Objection Handling", bk.objections),
                ("Business Profile - Value Proposition", bk.value_proposition),
            ]
            for label, val in bk_sections:
                if val and val.strip():
                    candidates.append(
                        {
                            "chunk_id": None,
                            "document_id": None,
                            "source": label,
                            "category": "business_profile",
                            "chunk_index": 0,
                            "content": f"{label} ({bk.niche or ''}): {val.strip()}",
                            "embedding_json": None,
                        }
                    )

        if not candidates:
            return []

        # 1. Try vector similarity via FAISS / SentenceTransformers if query embeds cleanly
        q_vec = self._encode_texts([query])
        scored: List[Tuple[float, Dict[str, Any]]] = []

        if q_vec is not None:
            cand_vecs = []
            valid_indices = []
            missing_texts = []
            missing_indices = []
            for idx, item in enumerate(candidates):
                if item["embedding_json"]:
                    cand_vecs.append(json.loads(item["embedding_json"]))
                    valid_indices.append(idx)
                else:
                    missing_texts.append(item["content"])
                    missing_indices.append(idx)

            if missing_texts:
                m_vecs = self._encode_texts(missing_texts)
                if m_vecs is not None:
                    for i, orig_idx in enumerate(missing_indices):
                        cand_vecs.append(m_vecs[i].tolist())
                        valid_indices.append(orig_idx)

            if cand_vecs:
                try:
                    import faiss

                    mat = np.asarray(cand_vecs, dtype=np.float32)
                    idx_faiss = faiss.IndexFlatIP(mat.shape[1])
                    idx_faiss.add(mat)
                    k = min(top_k, len(valid_indices))
                    scores_arr, ids_arr = idx_faiss.search(q_vec, k)
                    for sc, pos in zip(scores_arr[0], ids_arr[0]):
                        if pos >= 0:
                            scored.append((float(sc), candidates[valid_indices[pos]]))
                except Exception:
                    mat = np.asarray(cand_vecs, dtype=np.float32)
                    sims = (mat @ q_vec[0]).tolist()
                    for sc, orig_idx in zip(sims, valid_indices):
                        scored.append((float(sc), candidates[orig_idx]))
                    scored.sort(key=lambda x: x[0], reverse=True)
                    scored = scored[:top_k]

        # 2. Fallback to TF-IDF cosine similarity if embeddings weren't available
        if not scored:
            corpus = [c["content"] for c in candidates]
            vectorizer = TfidfVectorizer(stop_words="english")
            try:
                tfidf_matrix = vectorizer.fit_transform(corpus + [query])
                sims = cosine_similarity(tfidf_matrix[-1], tfidf_matrix[:-1]).flatten()
                for sc, item in zip(sims, candidates):
                    scored.append((float(sc), item))
                scored.sort(key=lambda x: x[0], reverse=True)
                scored = scored[:top_k]
            except ValueError:
                return []

        results = []
        for score, item in scored:
            if score < 0.08:
                continue
            results.append(
                {
                    "document_id": item["document_id"],
                    "source": item["source"],
                    "category": item["category"],
                    "chunk_index": item["chunk_index"],
                    "relevance_score": round(score, 4),
                    "excerpt": item["content"][:500],
                }
            )
        return results

    def answer_question(
        self,
        question: str,
        top_k: int = 4,
        category: Optional[str] = None,
    ) -> Dict[str, Any]:
        retrieved = self.retrieve(question, top_k=top_k, category=category)

        if not retrieved:
            return {
                "question": question,
                "answer": (
                    "I could not find relevant information in the uploaded business knowledge base "
                    "or company profile to answer this question. Please upload the relevant pricing, "
                    "policy, or service documentation so I can provide an accurate, cited answer."
                ),
                "grounded": False,
                "citations": [],
                "model": "rag_guardrail",
            }

        context_block = "\n\n".join(
            f"[Source {i+1}: {r['source']} | Relevance: {r['relevance_score']}]\n{r['excerpt']}"
            for i, r in enumerate(retrieved)
        )

        if llm_service.is_configured:
            system_msg = (
                "You are a strictly grounded Sales Knowledge Assistant. Answer the user's question "
                "ONLY using the provided context excerpts. Cite sources using [Source N]. "
                "If the provided context does not contain the answer, explicitly state that the "
                "information is unavailable in the knowledge base. NEVER invent prices, policies, "
                "discounts, or service terms."
            )
            res = llm_service.chat(
                [
                    {"role": "system", "content": system_msg},
                    {
                        "role": "user",
                        "content": f"Context:\n{context_block}\n\nQuestion: {question}",
                    },
                ],
                temperature=0.1,
                max_tokens=600,
            )
            if res["ok"] and res["content"]:
                return {
                    "question": question,
                    "answer": res["content"],
                    "grounded": True,
                    "citations": retrieved,
                    "model": res["model"],
                }

        # Deterministic grounded fallback when external LLM is unavailable
        summary_lines = [
            "Based on the retrieved business knowledge base documents:",
            *[f"- [{r['source']}] {r['excerpt']}" for r in retrieved[:3]],
        ]
        return {
            "question": question,
            "answer": "\n".join(summary_lines),
            "grounded": True,
            "citations": retrieved,
            "model": "extractive_fallback",
        }

    def get_stats(self) -> Dict[str, Any]:
        docs = self.db.query(Document).all()
        chunks = self.db.query(DocumentChunk).count()
        by_cat: Dict[str, int] = {}
        for d in docs:
            by_cat[d.category] = by_cat.get(d.category, 0) + 1
        faiss_exists = os.path.exists(os.path.join(settings.vector_store_dir, "knowledge.faiss"))
        return {
            "total_documents": len(docs),
            "total_chunks": chunks,
            "by_category": by_cat,
            "vector_index_ready": faiss_exists,
            "embedding_model": settings.EMBEDDING_MODEL,
        }
