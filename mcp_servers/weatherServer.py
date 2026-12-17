from fastmcp import FastMCP
import requests
import logging

logging.basicConfig(level=logging.INFO)

mcp = FastMCP("Weather Server")

@mcp.tool()
def get_city_weather(city: str) -> str:
    """Get the current weather for a given city."""
    if not city or not city.strip():
        return "Please provide a valid city name."

    url = f"https://wttr.in/{requests.utils.quote(city.strip())}?format=3"
    response = requests.get(url, timeout=10)
    response.raise_for_status()
    return response.text.strip()


if __name__ == "__main__":
    mcp.run(show_banner=False)