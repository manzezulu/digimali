from mcp.server.fastmcp import FastMCP
from .tools import register_tools

mcp = FastMCP(
    "digimali-mcp",
    host="0.0.0.0",
    port=8001,
    stateless_http=True,
)
register_tools(mcp)

if __name__ == "__main__":
    mcp.run(transport="streamable-http")
