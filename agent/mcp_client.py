from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client


class MCPToolClient:
    def __init__(self, url: str):
        self.url = url

    async def list_tools(self):
        async with streamablehttp_client(self.url) as (read, write, _):
            async with ClientSession(read, write) as session:
                await session.initialize()
                return await session.list_tools()

    async def call_tool(self, name: str, arguments: dict):
        async with streamablehttp_client(self.url) as (read, write, _):
            async with ClientSession(read, write) as session:
                await session.initialize()
                return await session.call_tool(name, arguments=arguments)
