import os

import requests  # pyright: ignore[reportMissingModuleSource]
from requests.exceptions import (  # pyright: ignore[reportMissingModuleSource]
    RequestException,
)


class DigiMaliError(Exception):
    """Raised when the DigiMali API returns an error or is unreachable."""


class DigiMaliInsufficientBalance(DigiMaliError):
    """DigiMali API 402: insufficient wallet balance."""


class DigiMaliClient:
    """Client for the DigiMali REST API (development endpoint by default).

    Authentication:
      - Most endpoints: ``Authorization: Token <token>`` header.
      - Profile endpoint (``POST /api/v1/fetch-profile``): email + password in
        the JSON body, no token header (per DigiMali docs).
    """

    def __init__(self, base_url: str, api_key: str, timeout: int = 10):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Token {self.api_key}",
            "Accept": "application/json",
        })

    # --------------------------------------------------- helpers
    def _request(self, method: str, path: str, **kwargs):
        url = f"{self.base_url}/{path.lstrip('/')}"
        try:
            response = self.session.request(
                method, url, timeout=self.timeout, **kwargs
            )
        except RequestException as exc:
            raise DigiMaliError(
                f"Network error calling DigiMali: {exc}"
            ) from exc

        if response.status_code == 204:
            return {
                "count": 0,
                "next": None,
                "previous": None,
                "results": [],
            }
        if response.status_code == 402:
            detail = response.text[:200]
            raise DigiMaliInsufficientBalance(
                f"DigiMali API error 402: {detail}"
            )
        if response.status_code >= 400:
            detail = response.text[:200]
            raise DigiMaliError(
                f"DigiMali API error {response.status_code}: {detail}"
            )
        if not response.content:
            return {}
        return response.json()

    # ------------------------------------------------- endpoints
    def get_merchant_profile(
        self,
        email: str | None = None,
        password: str | None = None,
    ) -> dict:
        """Retrieve profile information for the authenticated user.

        Endpoint: ``POST /api/v1/fetch-profile``
        Auth: email + password in the JSON body, no token header.
        """
        email = email or os.environ["DIGIMALI_EMAIL"]
        password = password or os.environ["DIGIMALI_PASSWORD"]
        url = f"{self.base_url}/api/v1/fetch-profile"
        try:
            response = requests.post(
                url,
                json={"email": email, "password": password},
                headers={"Accept": "application/json"},
                timeout=self.timeout,
            )
        except RequestException as exc:
            raise DigiMaliError(
                f"Network error calling DigiMali: {exc}"
            ) from exc

        if response.status_code >= 400:
            detail = response.text[:200]
            raise DigiMaliError(
                f"DigiMali API error {response.status_code}: {detail}"
            )
        if not response.content:
            return {}
        return response.json()

    def get_wallet_balance(self) -> dict:
        """Retrieve the real-time view of the wallet balance.

        Endpoint: ``GET /api/v1/balance/``
        Auth: ``Authorization: Token <token>``
        """
        return self._request("GET", "/api/v1/balance/")

    def get_electricity_transactions(
        self,
        page: int = 0,
        page_size: int = 5,
        date: str | None = None,
        start_date_time: str | None = None,
        end_date_time: str | None = None,
        txn_type: str | None = None,
    ) -> dict:
        """View electricity transactions for the authenticated merchant.

        Endpoint: ``GET /api/v1/meter/vend``
        DigiMali requires either ``date`` OR both ``start_date_time`` and
        ``end_date_time``. If none are given, defaults to the last 30 days.
        """
        from datetime import datetime, timedelta, timezone

        params = {"page": page, "page_size": page_size}

        if date is not None:
            params["date"] = date
        elif start_date_time is not None and end_date_time is not None:
            params["start_date_time"] = start_date_time
            params["end_date_time"] = end_date_time
        else:
            # Default: last 30 days (ISO 8601)
            now = datetime.now(timezone.utc)
            start = now - timedelta(days=30)
            params["start_date_time"] = start.strftime("%Y-%m-%dT%H:%M:%SZ")
            params["end_date_time"] = now.strftime("%Y-%m-%dT%H:%M:%SZ")

        if txn_type is not None:
            params["type"] = txn_type
        return self._request("GET", "/api/v1/meter/vend", params=params)

    def verify_meter(self, meter_no: str) -> dict:
        """Verify that a meter number is valid for prepaid electricity.

        Endpoint: ``POST /api/v1/meter/verify``
        Auth: ``Authorization: Token <token>``
        """
        if not meter_no.isdigit() or len(meter_no) != 11:
            raise ValueError("meter_no must be exactly 11 digits")
        return self._request(
            "POST",
            "/api/v1/meter/verify",
            json={"meter_no": meter_no},
        )

    def confirm_customer(self, meter_no: str) -> dict:
        """Confirm customer details for a meter.

        Falls back to meter verification.

        Endpoint: ``POST /api/v1/meter/merchant-confirm-customer``
        Auth: ``Authorization: Token <token>``
        Note: vendor-only endpoint (403 if the account is not a vendor or
        not verified).
        """
        if not meter_no.isdigit() or len(meter_no) != 11:
            raise ValueError("meter_no must be exactly 11 digits")
        return self._request(
            "POST",
            "/api/v1/meter/merchant-confirm-customer",
            json={"meter_no": meter_no},
        )

    def validate_purchase(self, amount: float, meter_no: str) -> dict:
        """Determine whether a proposed purchase can proceed.

        Composite check using confirmed DigiMali contracts:
          1. ``POST /api/v1/meter/merchant-confirm-customer`` — meter valid,
             customer can vend, amount within min/max bounds.
          2. ``GET /api/v1/balance/`` — wallet balance covers the amount.
        """
        if amount <= 0:
            raise ValueError("amount must be positive")

        customer = self.confirm_customer(meter_no)
        details_list = customer.get("customer_details") or []
        if not details_list:
            return {
                "approved": False,
                "reason": "customer not found",
                "balance": None,
                "bounds": {},
            }
        details = details_list[0].get("customer_details", {})

        if not details.get("can_vend", False):
            return {
                "approved": False,
                "reason": "customer cannot vend",
                "balance": None,
                "bounds": {},
            }

        min_amt = (details.get("min_vend_config") or {}).get("amt", 0)
        max_config = details.get("max_vend_config") or {}
        max_amt = max_config.get("amt", float("inf"))
        if amount < min_amt:
            return {
                "approved": False,
                "reason": f"below minimum ({min_amt})",
                "balance": None,
                "bounds": {"min": min_amt, "max": max_amt},
            }
        if amount > max_amt:
            return {
                "approved": False,
                "reason": f"above maximum ({max_amt})",
                "balance": None,
                "bounds": {"min": min_amt, "max": max_amt},
            }

        balance = self.get_wallet_balance()["balance"]
        if balance < amount:
            return {
                "approved": False,
                "reason": "insufficient balance",
                "balance": balance,
                "bounds": {"min": min_amt, "max": max_amt},
            }

        return {
            "approved": True,
            "reason": "ok",
            "balance": balance,
            "bounds": {"min": min_amt, "max": max_amt},
        }

    def purchase_electricity(
        self,
        amount: float,
        meter_no: str,
        merchant_id: str,
    ) -> dict:
        """Vend a normal electricity token on behalf of a merchant.

        Endpoint: ``POST /api/v1/meter/vend``
        Auth: ``Authorization: Token <token>``
        Requires a positive wallet balance; on success the token value is
        subtracted from the wallet.
        """
        if amount <= 0:
            raise ValueError("amount must be positive")
        if not meter_no.isdigit() or len(meter_no) != 11:
            raise ValueError("meter_no must be exactly 11 digits")
        return self._request(
            "POST",
            "/api/v1/meter/vend",
            json={
                "amt": amount,
                "merchant_id": merchant_id,
                "meter_no": meter_no,
            },
        )

    def claim_fbe(self, merchant_id: str, meter_no: str) -> dict:
        """Claim Free Basic Electricity tokens for an FBE-approved meter.

        Endpoint: ``POST /api/v1/meter/fbe-vend``
        Auth: ``Authorization: Token <token>``
        """
        if not meter_no.isdigit() or len(meter_no) != 11:
            raise ValueError("meter_no must be exactly 11 digits")
        return self._request(
            "POST",
            "/api/v1/meter/fbe-vend",
            json={
                "merchant_id": merchant_id,
                "meter_no": meter_no,
            },
        )

    def track_vend(self, merchant_id: str) -> dict:
        """Recover an in-flight merchant vend.

        Endpoint: ``GET /api/v1/track/{merchant_id}``
        Use the same ``merchant_id`` that was sent to ``purchase_electricity``.
        """
        return self._request("GET", f"/api/v1/track/{merchant_id}")
