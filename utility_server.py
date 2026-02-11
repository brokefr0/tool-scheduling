from fastmcp import FastMCP
import time

# Utility Server
# Run with: uvicorn utility_server:mcp.asgi_app --port 8003

mcp = FastMCP("UtilityServer")

@mcp.tool()
def get_time() -> str:
    """Returns the current local time."""
    return time.ctime()

@mcp.tool()
def echo(message: str) -> str:
    """Echoes the message back."""
    return f"Echo: {message}"

if __name__ == "__main__":
    mcp.run(transport="sse", port=8003)
