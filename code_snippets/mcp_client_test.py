
import asyncio
import os
from pathlib import Path

from fastmcp import Client
from fastmcp.client.transports import PythonStdioTransport

PROJECT_ROOT = Path(__file__).resolve().parent.parent

SERVER_FILE = (
    PROJECT_ROOT /
    "mcp_servers" /
    "knowledgeBase" /
    "knowledgeBaseServer.py"
)


async def main():

    env = os.environ.copy()

    existing_path = env.get("PYTHONPATH", "")

    env["PYTHONPATH"] = (
        f"{PROJECT_ROOT}{os.pathsep}{existing_path}"
        if existing_path
        else str(PROJECT_ROOT)
    )

    transport = PythonStdioTransport(
        script_path=str(SERVER_FILE),
        env=env,
        cwd=str(PROJECT_ROOT),
    )

    async with Client(transport) as client:

        tools = await client.list_tools()

        print(f"Available tools: {len(tools)}\n")

        for tool in tools:

            print("Tool Name:", tool.name)
            print("Description:", tool.description)

            if tool.name == "search_knowledge_base":

                result = await client.call_tool(
                    tool.name,
                    {
                        "query": "What is the company policy on remote work?"
                    }
                )

                print("\nResult:")
                print(result.data)


if __name__ == "__main__":
    asyncio.run(main())
