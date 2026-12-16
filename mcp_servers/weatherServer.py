from fastmcp import FastMCP
import requests
import logging

logging.basicConfig(level=logging.INFO)

mcp = FastMCP("Weather Server")

@mcp.tool()
def get_city_weather(city: str):
    url = f"https://wttr.in/{requests.utils.quote(city)}?format=3"
    response = requests.get(url, timeout=10)
    response.raise_for_status() #This will raise an HTTPError if the HTTP request returned an unsuccessful status code
    return response.text.strip()

mcp.run(show_banner=False)