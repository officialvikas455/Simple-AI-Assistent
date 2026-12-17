from datetime import datetime
from fastmcp import FastMCP

mcp = FastMCP("Utility Server", "1.0.0")


@mcp.tool()
def current_time() -> str:
    """Return the current date and time as a formatted string."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


@mcp.tool()
def calculate_sum(a: float, b: float) -> float:
    """Calculate the sum of two numbers."""
    return a + b


if __name__ == "__main__":
    mcp.run(show_banner=False)