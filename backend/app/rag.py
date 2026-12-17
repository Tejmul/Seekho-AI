"""Retrieval over the tutoring knowledge base, stored in Qdrant.

Two kinds of documents live in one collection, told apart by the `kind` payload:
  * misconception: a known Class 10 mistake with its probe question, counterexample,
    twin problem, Hinglish explanation and teach-back line (data/misconceptions.json)
  * concept: short concept notes per chapter (data/concepts.json)

Search is hybrid: dense Gemini embeddings capture meaning ("forgot the middle term"),
sparse BM25 captures exact maths tokens ("a+nd", "(x+3)^2"); Qdrant fuses both with
Distribution-Based Score Fusion (DBSF; it beat RRF at hit@3 in evals/, see README §5). Payload filters restrict results to the detected chapter.
"""
from __future__ import annotations

import json
import logging
import uuid
from dataclasses import dataclass
from functools import lru_cache
from typing import Literal

from qdrant_client import QdrantClient, models

from . import config
from .llm import get_llm

log = logging.getLogger("tutor.rag")
DENSE, SPARSE = "dense", "bm25"
Mode = Literal["hybrid", "dense", "sparse"]


@dataclass
class Hit:
    id: str
    kind: str
    score: float
    data: dict


def load_bank() -> list[dict]:
    return json.loads((config.DATA_DIR / "misconceptions.json").read_text())


def load_concepts() -> list[dict]:
    return json.loads((config.DATA_DIR / "concepts.json").read_text())


@lru_cache
def bank_by_id() -> dict[str, dict]:
    return {m["id"]: m for m in load_bank()}


def doc_text(entry: dict, kind: str) -> str:
    if kind == "concept":
        return f"{entry['title']}. {entry['text']}"
    return " | ".join([entry["title"], entry["pattern"], entry["description"], entry["why"],
                       "; ".join(entry.get("signals", []))])


@lru_cache
def _bm25():
    from fastembed import SparseTextEmbedding

    return SparseTextEmbedding("Qdrant/bm25")


def _sparse(text: str, query: bool) -> models.SparseVector:
    m = _bm25()
    emb = next(iter(m.query_embed(text) if query else m.embed([text])))
    return models.SparseVector(indices=emb.indices.tolist(), values=emb.values.tolist())


_client: QdrantClient | None = None


def client() -> QdrantClient:
    global _client
    if _client is None:
        if config.QDRANT_URL:
            _client = QdrantClient(url=config.QDRANT_URL, api_key=config.QDRANT_API_KEY, timeout=30)
        else:
            _client = QdrantClient(path=config.QDRANT_LOCAL_PATH)
    return _client


def embedder_id() -> str:
    """Which dense embedder built the vectors. Mixing embedders in one collection silently
    breaks retrieval, so the collection is rebuilt whenever this changes."""
    import hashlib

    kb = hashlib.sha1((config.DATA_DIR / "misconceptions.json").read_bytes()
                      + (config.DATA_DIR / "concepts.json").read_bytes()).hexdigest()[:8]
    base = "hashed-offline" if get_llm().offline else f"{config.GEMINI_EMBED_MODEL}@{config.EMBED_DIM}"
    return f"{base}#kb-{kb}"  # rebuild when the embedder OR the knowledge base content changes


def collection_name() -> str:
    """Physical collection for THIS embedder + knowledge-base version. Rebuilding a new version
    never deletes the collection that live traffic is using, and concurrent builders of the same
    version just upsert the same point ids (idempotent)."""
    import hashlib

    return f"{config.QDRANT_COLLECTION}__{hashlib.sha1(embedder_id().encode()).hexdigest()[:8]}"


def ingest(recreate: bool = False) -> int:
    c, name = client(), collection_name()
    if recreate and c.collection_exists(name):
        c.delete_collection(name)
    if not c.collection_exists(name):
        try:
            c.create_collection(
                name,
                vectors_config={DENSE: models.VectorParams(size=config.EMBED_DIM, distance=models.Distance.COSINE)},
                sparse_vectors_config={SPARSE: models.SparseVectorParams(modifier=models.Modifier.IDF)},
            )
            for field in ("kind", "chapter", "error_kind"):
                try:
                    c.create_payload_index(name, field, models.PayloadSchemaType.KEYWORD)
                except Exception:  # noqa: BLE001 - local mode ignores payload indexes
                    pass
        except Exception as e:  # noqa: BLE001 - another process created it first: fine
            log.info("collection %s already being created: %s", name, str(e)[:80])
    docs = [("misconception", m) for m in load_bank()] + [("concept", x) for x in load_concepts()]
    texts = [doc_text(e, k) for k, e in docs]
    dense = get_llm().embed(texts, "RETRIEVAL_DOCUMENT")
    points = [
        models.PointStruct(
            id=str(uuid.uuid5(uuid.NAMESPACE_URL, f"seekho/{e['id']}")),
            vector={DENSE: d, SPARSE: _sparse(t, query=False)},
            payload={"kind": k, "doc_id": e["id"], "chapter": e["chapter"], "embedder": embedder_id(),
                     "error_kind": e.get("error_kind", ""), "title": e["title"], "data": e},
        )
        for (k, e), t, d in zip(docs, texts, dense)
    ]
    if len(points) != len(docs):
        raise RuntimeError(f"built {len(points)} points for {len(docs)} documents")
    c.upsert(name, points=points, wait=True)
    log.info("ingested %s documents into %s", len(points), name)
    return len(points)


def ensure_ready() -> None:
    c, name = client(), collection_name()
    expected = len(load_bank()) + len(load_concepts())
    if not c.collection_exists(name) or c.count(name).count != expected:
        log.info("knowledge base %s missing or incomplete -> building", name)
        ingest()
    # drop collections from older embedder / knowledge-base versions
    for col in c.get_collections().collections:
        if col.name.startswith(config.QDRANT_COLLECTION) and col.name != name:
            try:
                c.delete_collection(col.name)
            except Exception:  # noqa: BLE001
                pass


def search(query: str, kind: str, chapters: list[str], limit: int = 5, mode: Mode = "hybrid") -> list[Hit]:
    flt = models.Filter(must=[
        models.FieldCondition(key="kind", match=models.MatchValue(value=kind)),
        models.FieldCondition(key="chapter", match=models.MatchAny(any=chapters)),
    ])
    c, name = client(), collection_name()
    if mode == "sparse":
        res = c.query_points(name, query=_sparse(query, True), using=SPARSE, query_filter=flt, limit=limit)
    else:
        dense = get_llm().embed([query], "RETRIEVAL_QUERY")[0]
        if mode == "dense":
            res = c.query_points(name, query=dense, using=DENSE, query_filter=flt, limit=limit)
        else:
            res = c.query_points(
                name,
                prefetch=[
                    models.Prefetch(query=dense, using=DENSE, filter=flt, limit=20),
                    models.Prefetch(query=_sparse(query, True), using=SPARSE, filter=flt, limit=20),
                ],
                query=models.FusionQuery(fusion=models.Fusion.DBSF),
                limit=limit,
            )
    return [Hit(p.payload["doc_id"], p.payload["kind"], p.score, p.payload["data"]) for p in res.points]


def find_misconceptions(query: str, chapter: str, limit: int = 5, mode: Mode = "hybrid") -> list[Hit]:
    return search(query, "misconception", [chapter, "general"], limit, mode)


def find_concepts(query: str, chapter: str, limit: int = 2) -> list[Hit]:
    return search(query, "concept", [chapter], limit)
