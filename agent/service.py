import json
import os
import re
from .mcp_client import MCPToolClient

MCP_URL = os.environ.get("MCP_SERVER_URL", "http://mcp:8001/mcp")


def choose_tool(message: str, tools, merchant_id: str) -> dict:
    text = message.lower()
    m = re.search(r"r\s*(\d+(?:\.\d+)?)", text)
    amount = float(m.group(1)) if m else None
    mm = re.search(r"\b(\d{11})\b", text)
    meter_no = mm.group(1) if mm else None

    if "afford" in text or "validate" in text or "can i" in text:
        return {"tool": "validate_purchase",
                "arguments": {"amount": amount if amount is not None else 500.0,
                              "meter_no": meter_no or "02378989876"}}

    if "purchase" in text or "buy" in text or "vend" in text:
        return {"tool": "purchase_electricity",
                "arguments": {"amount": amount if amount is not None else 200.0,
                              "meter_no": meter_no or "02378989876",
                              "merchant_id": merchant_id,
                              "confirmed": False}}

    if "transaction" in text or "history" in text or "last" in text:
        return {"tool": "get_transaction_history", "arguments": {"page_size": 5}}

    if "profile" in text or "account" in text or "merchant" in text:
        return {"tool": "get_merchant_profile", "arguments": {}}

    return {"tool": "get_wallet_balance", "arguments": {}}


def summarise(tool_name: str, result) -> str:
    """Extract readable text from an MCP CallToolResult / tuple."""
    import json

    if isinstance(result, tuple) and len(result) == 2:
        content_blocks, structured = result
        # If structured has "result" string, parse it if it's valid JSON
        if isinstance(structured, dict) and "result" in structured:
            raw = structured["result"]
            try:
                return json.dumps(json.loads(raw), indent=2)
            except (ValueError, TypeError):
                return str(raw)
        # Otherwise pull text from content blocks
        texts = []
        for block in content_blocks or []:
            text = getattr(block, "text", None)
            if text:
                try:
                    return json.dumps(json.loads(text), indent=2)
                except (ValueError, TypeError):
                    texts.append(text)
        if texts:
            return "\n".join(texts)

    # Fallback: CallToolResult object
    structured = getattr(result, "structuredContent", None)
    if structured is not None:
        if isinstance(structured, dict) and "result" in structured:
            raw = structured["result"]
            try:
                return json.dumps(json.loads(raw), indent=2)
            except (ValueError, TypeError):
                return str(raw)
        return json.dumps(structured, indent=2)

    content = getattr(result, "content", None) or []
    texts = []
    for block in content:
        text = getattr(block, "text", None)
        if text:
            try:
                return json.dumps(json.loads(text), indent=2)
            except (ValueError, TypeError):
                texts.append(text)
    if texts:
        return "\n".join(texts)

    return f"Tool {tool_name} returned no content"

async def handle_message(merchant_id: str, message: str) -> str:
    client = MCPToolClient(MCP_URL)
    tools = await client.list_tools()

    decision = choose_tool(message, tools, merchant_id)
    tool_name = decision["tool"]
    arguments = decision["arguments"]

    # Confirmation gate for paid purchases
    if tool_name == "purchase_electricity" and not arguments.get("confirmed", False):
        return (
            f"I can purchase R{arguments['amount']:.2f} of electricity for meter "
            f"{arguments['meter_no']}. Reply 'confirm' to proceed."
        )

    try:
        result = await client.call_tool(tool_name, arguments)
    except Exception as exc:
        return f"Tool call failed: {exc}"

    return summarise(tool_name, result)