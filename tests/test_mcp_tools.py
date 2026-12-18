import pytest
from mcp_server.server import mcp


@pytest.mark.asyncio
async def test_five_tools_registered():
    tools = await mcp.list_tools()
    names = {t.name for t in tools}
    expected = {
        "get_merchant_profile",
        "get_wallet_balance",
        "get_transaction_history",
        "validate_purchase",
        "purchase_electricity",
    }
    assert expected <= names
    for t in tools:
        assert t.description
        assert t.inputSchema
