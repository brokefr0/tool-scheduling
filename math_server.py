from fastmcp import FastMCP

# Math Server
# Run with: uvicorn math_server:mcp.asgi_app --port 8001

mcp = FastMCP("MathServer")

@mcp.tool()
def add(a: int, b: int) -> int:
    """Adds two integers."""
    return a + b

@mcp.tool()
def multiply(a: int, b: int) -> int:
    """Multiplies two integers."""
    return a * b

if __name__ == "__main__":
    # If run directly, run in SSE mode on port 8001
    mcp.run(transport="sse", port=8001)
