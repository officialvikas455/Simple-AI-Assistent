
import asyncio
from pathlib import Path
from fastmcp import Client

SERVER_FILE = "mcp_servers/weatherServer.py"

async def main():

    async with Client(Path(SERVER_FILE)) as client:

        tools = await client.list_tools()

        print(f"{SERVER_FILE} has {len(tools)} tools\n")

        for tool in tools:

            print("Tool Name          :", tool.name)
            print("Tool Description   :", tool.description)
            print("Input Schema       :", tool.input_schema)

            # Pass arguments according to the tool
            if tool.name == "current_time":
                arguments = {}

            elif tool.name == "get_city_weather":
                arguments = {
                    "city": "New York"
                }

            else:
                continue

            result = await client.call_tool(
                tool.name,
                arguments=arguments
            )

            print("Result             :", result.data)
            print()

if __name__ == "__main__":
    asyncio.run(main())
