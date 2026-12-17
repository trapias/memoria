"""Regression cases for filtering before graph ranking and logical deduplication."""

from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from mcp_memoria.core.memory_types import MemoryItem, MemoryType
from mcp_memoria.core.multi_recall import MultiRecall
from mcp_memoria.storage.qdrant_store import QdrantStore


@pytest.fixture
def store():
    db = QdrantStore(vector_size=2)
    db.create_collection("semantic")
    yield db
    db.client.close()


async def put(store, content, scope="a", *, parent=None, seed=False):
    item = MemoryItem(content=content, memory_type=MemoryType.SEMANTIC)
    payload = dict(item.to_payload(), scope=scope)
    if parent:
        payload.update(parent_id=parent, full_content="whole memory", is_chunk=True)
    vector = [1.0, 0.0] if seed else [0.0, 1.0]
    return await store.upsert("semantic", vector, payload, id=item.id)


def engine(store, neighbors):
    graph = SimpleNamespace(get_neighbors=AsyncMock(return_value=neighbors))
    embedder = SimpleNamespace(embed=AsyncMock(return_value=SimpleNamespace(embedding=[1.0, 0.0])))
    return MultiRecall(store, embedder, graph)


async def test_graph_filters_before_limit_and_detects_hidden_intermediate(store):
    seed = await put(store, "seed", seed=True)
    hidden = [await put(store, "hidden", "b") for _ in range(6)]
    indirect = await put(store, "behind hidden node")
    allowed = await put(store, "authorized")
    blocked = [{"memory_id": mid, "path": [seed, mid]} for mid in hidden]
    blocked.append({"memory_id": indirect, "path": [seed, hidden[0], indirect]})
    visible = [{"memory_id": allowed, "path": [seed, allowed]}]

    async def recall(neighbors):
        hits = await engine(store, neighbors).hybrid_recall(
            "unrelated", ["semantic"], limit=2, filters={"scope": "a"}
        )
        return [(hit.memory.id, hit.score) for hit in hits]

    expected = await recall(visible)
    assert [mid for mid, _ in expected] == [seed, allowed]
    assert await recall(blocked + visible) == expected
    assert await recall(blocked[-1:]) == expected[:1]


async def test_graph_resolves_parents_and_chunks_once(store):
    seed = await put(store, "seed", seed=True)
    parent = str(uuid4())
    chunk = await put(store, "first", parent=parent)
    await put(store, "second", parent=parent)
    other = await put(store, "other")
    neighbors = [{"memory_id": mid, "path": [seed, mid]} for mid in (parent, chunk, other)]
    hits = await engine(store, neighbors).hybrid_recall(
        "unrelated", ["semantic"], limit=4, filters={"scope": "a"}
    )
    assert [hit.memory.id for hit in hits] == [seed, parent, other]
    assert hits[1].memory.content == "whole memory"


async def test_keyword_cannot_override_required_text(store):
    await put(store, "target forbidden")
    allowed = await put(store, "target required")
    hits = await engine(store, []).hybrid_recall(
        "target", ["semantic"], filters={"__text_match": "required"}
    )
    assert [hit.memory.id for hit in hits] == [allowed]


async def test_implicit_project_neighbors_apply_filters_before_limit(store):
    from uuid import UUID

    from mcp_memoria.core.graph_manager import GraphManager

    graph = object.__new__(GraphManager)
    graph._qdrant = store
    seed = str(UUID(int=1))
    allowed = str(UUID(int=15))
    for n in range(1, 16):
        payload = {"project": "same", "scope": "a" if n in (1, 15) else "b"}
        await store.upsert("semantic", [1.0, 0.0], payload, id=str(UUID(int=n)))
    neighbors = await graph._get_project_neighbors(seed, {seed}, limit=1, filters={"scope": "a"})
    assert [n["memory_id"] for n in neighbors] == [allowed]


async def test_related_formats_wiki_relation_from_graph_manager():
    from mcp_memoria.server import MemoriaServer

    neighbor = {"memory_id": str(uuid4()), "depth": 1, "relation": "wiki"}
    graph = SimpleNamespace(get_neighbors=AsyncMock(return_value=[neighbor]))
    server = SimpleNamespace(_get_graph_manager=AsyncMock(return_value=graph))
    text = await MemoriaServer._handle_tool(
        server, "memoria_related", {"memory_id": str(uuid4()), "relation_types": ["wiki"]}
    )
    assert neighbor["memory_id"] in text and "wiki" in text
