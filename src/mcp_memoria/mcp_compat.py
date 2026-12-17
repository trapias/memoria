"""Memoria's four low-level MCP handlers on the 1.x and 2.x Python SDKs.

Hosts extend the decorated base handlers via request_handlers[RequestType].
On 2.x keep this small composition surface while using native dispatch,
capabilities, connections and extension handlers for the wire protocol.
"""

from base64 import b64encode
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any

import anyio
import jsonschema
from mcp import types
from mcp.client.session import ClientSession
from mcp.server import Server as SDKServer
from mcp.server.lowlevel.helper_types import ReadResourceContents
from mcp.shared.memory import create_client_server_memory_streams

if hasattr(SDKServer, "list_tools"):
    Server = SDKServer
    ServerResult = types.ServerResult
else:

    @dataclass(frozen=True)
    class ServerResult:
        """Local adapter only. SDK 2.x wire handlers return the native result."""

        root: Any

    class Server(SDKServer):
        def __init__(self, name: str):
            super().__init__(name)
            self.request_handlers = {}

        def _bind(self, method, request_type, params_type, handler):
            self.request_handlers[request_type] = handler

            async def dispatch(ctx, params):
                request = request_type(method=method, params=params)
                result = await self.request_handlers[request_type](request)
                return result.root

            self.add_request_handler(method, params_type, dispatch)

        def list_tools(self):
            def register(callback):
                async def handler(request):
                    return ServerResult(types.ListToolsResult(tools=await callback()))

                self._bind(
                    "tools/list", types.ListToolsRequest, types.PaginatedRequestParams, handler
                )
                return callback

            return register

        def call_tool(self):
            def register(callback):
                async def handler(request):
                    params = request.params
                    args = params.arguments or {}
                    # Use the final host schema, even when a client calls before tools/list.
                    listing = await self.request_handlers[types.ListToolsRequest](
                        types.ListToolsRequest(method="tools/list")
                    )
                    tool = next((t for t in listing.root.tools if t.name == params.name), None)
                    if tool is None:
                        return _tool_error("Unknown tool")
                    try:
                        jsonschema.validate(args, tool.input_schema)
                    except jsonschema.ValidationError as exc:
                        # Some fields are credentials. Do not echo argument values.
                        return _tool_error(f"Input validation error ({exc.validator})")
                    content = await callback(params.name, args)
                    return ServerResult(types.CallToolResult(content=content))

                self._bind(
                    "tools/call", types.CallToolRequest, types.CallToolRequestParams, handler
                )
                return callback

            return register

        def list_resources(self):
            def register(callback):
                async def handler(request):
                    return ServerResult(types.ListResourcesResult(resources=await callback()))

                self._bind(
                    "resources/list",
                    types.ListResourcesRequest,
                    types.PaginatedRequestParams,
                    handler,
                )
                return callback

            return register

        def read_resource(self):
            def register(callback):
                async def handler(request):
                    uri = request.params.uri
                    values = await callback(uri)
                    if isinstance(values, types.ReadResourceResult):
                        return ServerResult(values)
                    if isinstance(values, (str, bytes)):
                        values = [ReadResourceContents(content=values)]
                    return ServerResult(
                        types.ReadResourceResult(
                            contents=[_resource_content(uri, item) for item in values]
                        )
                    )

                self._bind(
                    "resources/read",
                    types.ReadResourceRequest,
                    types.ReadResourceRequestParams,
                    handler,
                )
                return callback

            return register


def _tool_error(message):
    return ServerResult(
        types.CallToolResult(content=[types.TextContent(type="text", text=message)], isError=True)
    )


def _resource_content(uri, item):
    if isinstance(item.content, str):
        return types.TextResourceContents(
            uri=uri, text=item.content, mimeType=item.mime_type or "text/plain", _meta=item.meta
        )
    return types.BlobResourceContents(
        uri=uri,
        blob=b64encode(item.content).decode("ascii"),
        mimeType=item.mime_type or "application/octet-stream",
        _meta=item.meta,
    )


@asynccontextmanager
async def create_connected_server_and_client_session(server, *, raise_exceptions=False, **kwargs):
    """Connect via the SDK memory streams on both SDK generations."""
    async with (
        create_client_server_memory_streams() as (client, host),
        anyio.create_task_group() as tasks,
    ):
        tasks.start_soon(
            server.run, *host, server.create_initialization_options(), raise_exceptions
        )
        try:
            async with ClientSession(*client, **kwargs) as session:
                await session.initialize()
                yield session
        finally:
            tasks.cancel_scope.cancel()
