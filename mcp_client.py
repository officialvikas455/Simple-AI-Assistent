import json
import os
import sys
from contextlib import AsyncExitStack
from pathlib import Path
from typing import Any

from fastmcp import Client
from fastmcp.client.transports import PythonStdioTransport

from Utilities.utilities import log

PROJECT_ROOT = Path(__file__).resolve().parent

DEFAULT_MCP_SERVERS = {
    "utility": PROJECT_ROOT / "mcp_servers" / "utilityServer.py",
    "weather": PROJECT_ROOT / "mcp_servers" / "weatherServer.py",
    "knowledge_base": PROJECT_ROOT / "mcp_servers" / "knowledgeBase" / "knowledgeBaseServer.py",
}


def _build_server_env() -> dict[str, str]:
    """Build subprocess environment with PROJECT_ROOT on PYTHONPATH."""
    env = os.environ.copy()
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = (
        f"{PROJECT_ROOT}{os.pathsep}{existing}"
        if existing
        else str(PROJECT_ROOT)
    )
    return env


def _mcp_tool_to_openai_schema(tool: Any) -> dict[str, Any]:
    """Convert an MCP Tool definition into an OpenAI chat-completions tool schema."""
    schema = getattr(tool, "input_schema", None)
    if schema is None:
        schema = getattr(tool, "inputSchema", None)
    raw_schema = dict(schema or {})
    parameters: dict[str, Any] = {
        "type": raw_schema.get("type", "object"),
        "properties": raw_schema.get("properties", {}),
        "required": raw_schema.get("required", []),
    }
    return {
        "type": "function",
        "function": {
            "name": tool.name,
            "description": (tool.description or "").strip(),
            "parameters": parameters,
        },
    }


def _format_call_result(result: Any) -> str:
    """Extract a readable string from a FastMCP CallToolResult."""
    if result.data is not None:
        if isinstance(result.data, (dict, list)):
            return json.dumps(result.data)
        return str(result.data)

    text_parts = [
        block.text
        for block in (result.content or [])
        if getattr(block, "text", None) is not None
    ]
    return "\n".join(text_parts)


class MCPManager:
    """Manages connections, tool discovery, and tool execution across MCP servers."""

    def __init__(self, servers: dict[str, Path] | None = None):
        self._servers = servers or DEFAULT_MCP_SERVERS
        self._stack = AsyncExitStack()
        self._tool_to_client: dict[str, Client] = {}
        self.tools: list[dict[str, Any]] = []

    async def __aenter__(self) -> "MCPManager":
        env = _build_server_env()

        for server_name, script_path in self._servers.items():
            transport = PythonStdioTransport(
                script_path=str(script_path),
                env=env,
                cwd=str(PROJECT_ROOT),
                python_cmd=sys.executable,
            )
            client = await self._stack.enter_async_context(Client(transport))
            discovered = await client.list_tools()

            for tool in discovered:
                if tool.name in self._tool_to_client:
                    log(f"Duplicate MCP tool '{tool.name}' from '{server_name}' skipped", level="WARN")
                    continue
                self._tool_to_client[tool.name] = client
                self.tools.append(_mcp_tool_to_openai_schema(tool))

            tool_names = ", ".join(t.name for t in discovered) or "(none)"
            log(f"Connected MCP server '{server_name}' tools: {tool_names}")

        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self._stack.aclose()

    async def call_tool(self, tool_call: Any) -> str:
        """Execute a model tool_call object through the owning MCP server."""
        name = tool_call.function.name
        raw_args = tool_call.function.arguments or "{}"
        args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args

        print(f"[TOOL] {name} | Args: {args}")

        client = self._tool_to_client.get(name)
        if client is None:
            return f"Unknown tool: {name}"

        result = await client.call_tool(name, args)
        output = _format_call_result(result)
        print(f"[RESULT] {output}")
        return output
