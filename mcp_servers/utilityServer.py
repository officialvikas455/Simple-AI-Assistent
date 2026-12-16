from datetime import datetime
from fastmcp import FastMCP
from sqlalchemy import false, false, true

mcp = FastMCP("Utility Server", "1.0.0")

@mcp.tool()
def current_time():
    """Return the current date and time as a formatted string."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

@mcp.tool()
def calculate_sum(a: int, b: int):
    """Calculate the sum of two numbers."""
    return a + b


mcp.run(show_banner= false)