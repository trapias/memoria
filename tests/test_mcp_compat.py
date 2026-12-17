"""Public SDK interoperability and Team-style decorator composition."""

from unittest.mock import AsyncMock

from mcp import types
from mcp.server.lowlevel.helper_types import ReadResourceContents

from mcp_memoria.mcp_compat import Server, create_connected_server_and_client_session
from mcp_memoria.server import MemoriaServer


async def test_sdk_round_trip_preserves_links_validates_tools_and_reads_resources():
    host = object.__new__(MemoriaServer)
    host.server = Server("protocol-test")
    host._register_tools()
    host._register_resources()
    original = host.server.request_handlers[types.ListToolsRequest]

    @host.server.list_tools()
    async def extended():
        response = await original(types.ListToolsRequest(method="tools/list"))
        return [
            *response.root.tools,
            types.Tool(
                name="extra",
                inputSchema={
                    "type": "object",
                    "required": ["name"],
                    "properties": {"name": {"type": "string"}},
                    "additionalProperties": False,
                },
            ),
        ]

    uri = "skill://projects/p1/build/SKILL.md"

    @host.server.read_resource()
    async def resource(requested):
        assert str(requested) == uri
        return [ReadResourceContents(content="# Build", mime_type="text/markdown")]

    host._handle_tool = AsyncMock(
        side_effect=[
            "plain",
            [
                types.TextContent(type="text", text="first"),
                types.ResourceLink(
                    type="resource_link", uri=uri, name="build", mimeType="text/markdown"
                ),
            ],
        ]
    )
    async with create_connected_server_and_client_session(host.server) as client:
        tools = await client.list_tools()
        assert {"extra", "memoria_recall"} <= {t.name for t in tools.tools}
        assert len((await client.list_resources()).resources) == 5
        invalid = await client.call_tool("extra", {"name": 42})
        assert invalid.model_dump(by_alias=True)["isError"]
        host._handle_tool.assert_not_awaited()
        plain = await client.call_tool("memoria_recall", {"query": "hello"})
        assert [block.text for block in plain.content] == ["plain"]
        mixed = await client.call_tool("extra", {"name": "build"})
        assert [block.type for block in mixed.content] == ["text", "resource_link"]
        assert str(mixed.content[1].uri) == uri
        read = await client.read_resource(mixed.content[1].uri)
        assert read.contents[0].text == "# Build"
        assert read.contents[0].model_dump(by_alias=True)["mimeType"] == "text/markdown"
