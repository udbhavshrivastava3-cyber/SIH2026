"""RAG pipeline: ingest -> chunk -> embed -> store -> retrieve.

Embeddings: provider embed() if available (OpenAI/Ollama), else a deterministic
hash-based fallback so RAG works even without a paid embedding API.

Vector storage & retrieval:
- Embeddings are stored in a JSON column (portable across SQLite and Postgres).
- On PostgreSQL with the pgvector extension available, retrieval runs as true
  in-database cosine KNN (embedding::text::vector <=> query), keeping the write
  path portable. The pgvector expression index upgrade path (dedicated vector
  column + ivfflat/hnsw index) is documented in the README.
- Everywhere else (SQLite dev, degraded Postgres without pgvector), retrieval
  computes cosine similarity in Python — same results, smaller corpus scale.
"""
from __future__ import annotations

import hashlib
import logging
import math
import re

from sqlalchemy.orm import Session

from app.ai.providers import get_provider, AIError
from app.core.config import settings
from app.models import KnowledgeDocument, KnowledgeChunk

logger = logging.getLogger(__name__)

CHUNK_SIZE = 900       # characters
CHUNK_OVERLAP = 150

# ---------------------------------------------------------------- embeddings

def _hash_embedding(text: str, dim: int = 256) -> list[float]:
    """Deterministic bag-of-words hashing embedding (fallback, no API needed)."""
    vec = [0.0] * dim
    tokens = re.findall(r"[a-zA-Z\u0900-\u097F]{3,}", text.lower())
    if not tokens:
        return vec
    for tok in tokens:
        h = int(hashlib.md5(tok.encode("utf-8")).hexdigest(), 16)
        idx = h % dim
        sign = 1.0 if (h >> 8) % 2 == 0 else -1.0
        vec[idx] += sign
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def embed_text(text: str) -> list[float]:
    """Try provider embeddings; fall back to hash embeddings."""
    try:
        provider = get_provider()
        return provider.embed(text[:4000])
    except (AIError, NotImplementedError, Exception):  # noqa: BLE001
        return _hash_embedding(text)


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)

# ---------------------------------------------------------------- ingestion

def chunk_text(text: str) -> list[str]:
    text = re.sub(r"\s+", " ", (text or "")).strip()
    if not text:
        return []
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + CHUNK_SIZE, len(text))
        # prefer breaking at sentence end
        if end < len(text):
            window = text[start:end]
            dot = window.rfind(". ")
            if dot > CHUNK_SIZE // 2:
                end = start + dot + 1
        chunks.append(text[start:end].strip())
        start = end - CHUNK_OVERLAP if end < len(text) else end
    return [c for c in chunks if len(c) > 30]


def ingest_document(db: Session, title: str, content: str, category: str,
                    language: str = "en", source_url: str | None = None) -> KnowledgeDocument:
    doc = KnowledgeDocument(
        title=title,
        category=category,
        language=language,
        source_url=source_url,
        is_active=True,
    )
    db.add(doc)
    db.flush()

    for i, chunk in enumerate(chunk_text(content)):
        emb = embed_text(chunk)
        db.add(KnowledgeChunk(
            document_id=doc.id,
            chunk_index=i,
            content=chunk,
            embedding=emb,
            metadata_json={"category": category, "language": language, "title": title},
        ))
    db.commit()
    return doc

# ---------------------------------------------------------------- retrieval

_PGVECTOR_PROBED = False
_PGVECTOR_OK = False


def _reset_pgvector_probe_for_tests() -> None:
    global _PGVECTOR_PROBED, _PGVECTOR_OK
    _PGVECTOR_PROBED = False
    _PGVECTOR_OK = False


def _pgvector_ready(db: Session) -> bool:
    """True when the bound DB is PostgreSQL with the pgvector extension usable."""
    global _PGVECTOR_PROBED, _PGVECTOR_OK
    if _PGVECTOR_PROBED:
        return _PGVECTOR_OK
    _PGVECTOR_PROBED = True
    try:
        if db.bind is None or db.bind.dialect.name != "postgresql":
            return False
        from sqlalchemy import text

        try:
            has_ext = db.execute(
                text("SELECT 1 FROM pg_extension WHERE extname = 'vector'")
            ).scalar()
            if not has_ext:
                # pgvector image ships the extension; creating it needs owner
                # rights — if this fails we silently stay on the Python path.
                db.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
                db.commit()
            _PGVECTOR_OK = True
        except Exception:  # noqa: BLE001
            logger.info("pgvector extension unavailable — using in-Python cosine retrieval")
            _PGVECTOR_OK = False
    except Exception:  # noqa: BLE001
        _PGVECTOR_OK = False
    return _PGVECTOR_OK


def _retrieve_pgvector(db: Session, q_emb: list[float], top_k: int) -> list[dict] | None:
    """In-database cosine KNN on Postgres. Returns None to signal fallback."""
    try:
        from sqlalchemy import text

        vec = "[" + ",".join(f"{x:.8g}" for x in q_emb) + "]"
        sql = text(
            """
            SELECT c.id, c.content, c.document_id,
                   1 - (c.embedding::text::vector <=> CAST(:q AS vector)) AS score
            FROM knowledge_chunks c
            JOIN knowledge_documents d ON d.id = c.document_id
            WHERE d.is_active = true AND c.embedding IS NOT NULL
            ORDER BY c.embedding::text::vector <=> CAST(:q AS vector)
            LIMIT :k
            """
        )
        rows = db.execute(sql, {"q": vec, "k": top_k}).all()
        if not rows:
            return []
        doc_ids = {r.document_id for r in rows}
        docs = {
            d.id: d
            for d in db.query(KnowledgeDocument)
            .filter(KnowledgeDocument.id.in_(doc_ids))
            .all()
        }
        return [
            {
                "content": r.content,
                "title": docs[r.document_id].title if r.document_id in docs else "",
                "source_url": docs[r.document_id].source_url if r.document_id in docs else None,
                "score": round(float(r.score), 4),
            }
            for r in rows
        ]
    except Exception:  # noqa: BLE001
        logger.warning("pgvector retrieval failed — falling back to Python cosine", exc_info=True)
        return None


def retrieve(db: Session, query: str, top_k: int = 4) -> list[dict]:
    """Vector search over knowledge chunks. Returns [{content, title, source_url, score}]."""
    q_emb = embed_text(query)

    if _pgvector_ready(db):
        result = _retrieve_pgvector(db, q_emb, top_k)
        if result is not None:
            return result
        # None => pgvector broke at query time; probe reset so next call retries
        # after repair, but fall through to the portable path now.
        _reset_pgvector_probe_for_tests()

    chunks = (
        db.query(KnowledgeChunk)
        .join(KnowledgeDocument)
        .filter(KnowledgeDocument.is_active == True)  # noqa: E712
        .all()
    )
    docs = {d.id: d for d in db.query(KnowledgeDocument).filter(KnowledgeDocument.is_active == True).all()}  # noqa: E712

    scored = []
    for c in chunks:
        emb = c.embedding or []
        sim = cosine_similarity(q_emb, emb)
        d = docs.get(c.document_id)
        scored.append({
            "content": c.content,
            "title": d.title if d else "",
            "source_url": d.source_url if d else None,
            "score": round(sim, 4),
        })

    scored.sort(key=lambda x: x["score"], reverse=True)
    return scored[:top_k]
