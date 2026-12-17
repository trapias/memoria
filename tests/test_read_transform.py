"""The server owns the read projection, independently of client inputs."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from mcp_memoria.core.memory_types import MemoryItem, MemoryType, RecallResult
from mcp_memoria.server import MemoriaServer


@pytest.mark.parametrize("name", ["memoria_search", "memoria_recall"])
async def test_server_read_transform(name):
    server = object.__new__(MemoriaServer)
    server.graph_manager = None
    hit = RecallResult(
        memory=MemoryItem(content="previous", memory_type=MemoryType.PROCEDURAL), score=1
    )
    read = AsyncMock(return_value=[hit])
    server.memory_manager = SimpleNamespace(search=read, recall=read)
    scope = {"must": [{"key": "project_id", "match": {"value": "A"}}]}
    transform = AsyncMock(
        return_value=[
            hit.model_copy(update={"memory": hit.memory.model_copy(update={"content": "updated"})})
        ]
    )
    args = {"query": "build", "result_transform": transform}
    assert "previous" in await server._handle_tool(name, args)
    transform.assert_not_awaited()
    text = await server._handle_tool(name, args, access_filter=scope, result_transform=transform)
    assert "updated" in text and "previous" not in text
    assert read.await_args.kwargs["filters"] == {"__filter": scope}
    transform.assert_awaited_once_with([hit])
