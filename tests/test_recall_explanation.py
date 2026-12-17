"""Opt-in ranking diagnostics must track actual votes, never inferred ones."""

import hashlib
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

from mcp_memoria.core.memory_types import MemoryItem, MemoryType
from mcp_memoria.core.multi_recall import MultiRecall
from mcp_memoria.storage.qdrant_store import QdrantStore


def item(label):
    return MemoryItem(content=label, memory_type=MemoryType.PROCEDURAL)


def test_rrf_explanation_keeps_order_and_separates_similarity():
    engine = MultiRecall(None, None)
    a, b = item("solo grafo"), item("backup")
    votes = ([(b.id, b, 0.81)], [(b.id, b, 0.2)], [(a.id, a), (b.id, b)])
    baseline = engine._rrf_fuse(*votes)
    explained = engine._rrf_fuse(*votes, explain=True, query="backup")
    assert [(h.memory.id, h.score) for h in explained] == [(h.memory.id, h.score) for h in baseline]
    info = explained[0].explanation
    assert info["rank"] == 1
    assert info["similarity"] == 0.81
    assert info["contributions"] == {"semantic": 1 / 61, "keyword": 0.5 / 61, "graph": 0.3 / 62}
    assert info["rrf_score"] == sum(info["contributions"].values())
    assert info["matched_terms"] == ["backup"]
    assert explained[1].explanation["found_by"] == ["graph"]
    assert "similarity" not in explained[1].explanation
    assert "matched_terms" not in explained[1].explanation


async def test_unavailable_semantic_strategy_preserves_keyword_chunk_evidence():
    db = QdrantStore(vector_size=2)
    db.create_collection("procedural")
    parent = str(uuid4())
    for text in ("backup giornaliero", "altro passaggio"):
        payload = dict(
            item(text).to_payload(), is_chunk=True, parent_id=parent, full_content="Testo completo"
        )
        await db.upsert("procedural", [0.0, 1.0], payload)
    engine = MultiRecall(
        db, SimpleNamespace(embed=AsyncMock(side_effect=RuntimeError("unavailable")))
    )
    hits = await engine.hybrid_recall("backup", ["procedural"], explain=True)
    assert len(hits) == 1 and hits[0].memory.id == parent
    assert hits[0].explanation["passage"] == "backup giornaliero"
    assert hits[0].explanation["found_by"] == ["keyword"]
    assert "similarity" not in hits[0].explanation
    db.client.close()


def test_verified_revision_breaks_only_equal_scores():
    engine = MultiRecall(None, None, semantic_weight=1, keyword_weight=1)
    a, b = item("ipotesi"), item("procedura approvata")
    a.metadata.update(verified=True, last_verified="2026-01-01")
    votes = ([(a.id, a, 0.9), (b.id, b, 0.8)], [(b.id, b, 1), (a.id, a, 0.9)], [])
    assert engine._rrf_fuse(*votes)[0].memory.id == a.id
    digest = hashlib.sha256(f"{b.id}\n{b.content}".encode()).hexdigest()
    approved = {digest: datetime(2026, 1, 1, tzinfo=UTC)}
    result = engine._rrf_fuse(*votes, explain=True, verified_procedures=approved)
    assert result[0].memory.id == b.id
    assert result[0].explanation["source_type"] == "verified_procedure"
    assert result[0].explanation["last_verified"].startswith("2026-01-01")
    assert engine._rrf_fuse(votes[0], [], [], verified_procedures=approved)[0].memory.id == a.id
    b.content = "nuova versione"
    assert engine._rrf_fuse(*votes, verified_procedures=approved)[0].memory.id == a.id


async def test_visible_winning_chunk_supplies_the_excerpt_and_rank():
    db = QdrantStore(vector_size=2)
    db.create_collection("procedural")
    parent = str(uuid4())
    for text, vector, scope in (
        ("wrong project", [1.0, 0.0], "b"),
        ("less relevant", [0.8, 0.6], "a"),
        ("winning excerpt", [1.0, 0.0], "a"),
    ):
        payload = dict(
            item(text).to_payload(),
            is_chunk=True,
            parent_id=parent,
            full_content="full",
            scope=scope,
        )
        await db.upsert("procedural", vector, payload)
    engine = MultiRecall(
        db, SimpleNamespace(embed=AsyncMock(return_value=SimpleNamespace(embedding=[1.0, 0.0])))
    )
    hits = await engine.hybrid_recall("query", ["procedural"], filters={"scope": "a"}, explain=True)
    assert len(hits) == 1
    assert hits[0].explanation["passage"] == "winning excerpt"
    assert hits[0].explanation["contributions"] == {"semantic": 1 / 61}
    db.client.close()
