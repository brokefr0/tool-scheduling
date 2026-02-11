from fastmcp import FastMCP

# String Server
# Run with: uvicorn string_server:mcp.asgi_app --port 8002

mcp = FastMCP("StringServer")

@mcp.tool()
def concat(a: str, b: str) -> str:
    """Concatenates two strings."""
    return a + b

@mcp.tool()
def to_upper(text: str) -> str:
    """Converts text to uppercase."""
    return text.upper()

@mcp.tool()
def reverse(text: str) -> str:
    """Reverses a string."""
    return text[::-1]

if __name__ == "__main__":
    mcp.run(transport="sse", port=8002)
