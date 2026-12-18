import json

from digimali_client.factory import get_client


def _to_json(data) -> str:
    if data is None:
        return json.dumps({"error": "No data returned from DigiMali API"})
    return json.dumps(data, indent=2, default=str)


def register_tools(mcp):
    @mcp.tool()
    def get_merchant_profile() -> str:
        """Retrieve merchant account information for the authenticated user.

        :returns: JSON string of the merchant profile, tokens and wallets.
        """
        return _to_json(_redact_profile(get_client().get_merchant_profile()))

    @mcp.tool()
    def get_wallet_balance() -> str:
        """Retrieve the real-time wallet balance for the authenticated merchant.

        :returns: JSON string with balance, last updated time, opening balance and threshold.
        """
        return _to_json(_redact_profile(get_client().get_wallet_balance()))

    @mcp.tool()
    def get_transaction_history(
        page: int = 0,
        page_size: int = 5,
        start_date_time: str | None = None,
        end_date_time: str | None = None,
        txn_type: str | None = None,
    ) -> str:
        """Retrieve and filter historical electricity transactions.

        :param page: Page number (default 0).
        :param page_size: Records per page (max 10).
        :param start_date_time: ISO 8601 start datetime filter.
        :param end_date_time: ISO 8601 end datetime filter.
        :param txn_type: Transaction type filter: fbe, reg, or mct.
        :returns: JSON string of paginated transactions.
        """
        if page_size > 10:
            raise ValueError("page_size must be 10 or fewer")
        if txn_type is not None and txn_type not in ("fbe", "reg", "mct"):
            raise ValueError("txn_type must be one of fbe, reg, mct")
        return _to_json(
            get_client().get_electricity_transactions(
                page=page,
                page_size=page_size,
                start_date_time=start_date_time,
                end_date_time=end_date_time,
                txn_type=txn_type,
            )
        )

    @mcp.tool()
    def validate_purchase(amount: float, meter_no: str) -> str:
        """Determine whether a proposed purchase can proceed.

        :param amount: Purchase amount in ZAR (must be positive).
        :param meter_no: Target meter number (exactly 11 digits).
        :returns: JSON string with approved, reason, balance and bounds.
        """
        if amount <= 0:
            raise ValueError("amount must be positive")
        return _to_json(get_client().validate_purchase(amount, meter_no))

    @mcp.tool()
    def purchase_electricity(
        amount: float,
        meter_no: str,
        merchant_id: str,
        confirmed: bool = False,
    ) -> str:
        """Execute an authorised and confirmed sandbox purchase.

        :param amount: Purchase amount in ZAR (must be positive).
        :param meter_no: Target meter number (exactly 11 digits).
        :param merchant_id: Merchant tracking UUID.
        :param confirmed: Must be True to execute the purchase.
        :returns: JSON string with the vend result and token reference.
        """
        if amount <= 0:
            raise ValueError("amount must be positive")
        if not confirmed:
            raise ValueError("Purchase must be explicitly confirmed")
        return _to_json(
            get_client().purchase_electricity(
                amount=amount, meter_no=meter_no, merchant_id=merchant_id
            )
        )


def _redact_profile(data):
    if not isinstance(data, dict):
        return data
    cleaned = dict(data)
    if isinstance(cleaned.get("tokens"), list):
        cleaned["tokens"] = [
            {**t, "token": "***REDACTED***"} if "token" in t else t
            for t in cleaned["tokens"]
        ]
    return cleaned
