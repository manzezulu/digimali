import uuid

from .client import DigiMaliClient


class MockDigiMaliClient(DigiMaliClient):
    def __init__(self):
        super().__init__("http://mock.invalid", "mock-key")

    def get_merchant_profile(
        self, email: str | None = None, password: str | None = None
    ) -> dict:
        _ = password
        return {
            "additional_contacts": [],
            "address_json": {},
            "email": email or "sandbox@example.com",
            "first_name": "Test Merchant",
            "last_name": "",
            "merchant_url": "",
            "payment_facilitator": "",
            "phone_number": "",
            "tokens": [{"primary": True, "token": "mock-token"}],
            "wallets": [{"default": True, "id": "mock-wallet-id"}],
        }

    def get_wallet_balance(self) -> dict:
        return {
            "balance": 1000000.00,
            "last_updated_time": "2025-12-29T16:51:19+02:00",
            "opening_balance": 1000000.00,
            "threshold": 0,
        }

    def get_electricity_transactions(
        self, page=0, page_size=5, date=None, start_date_time=None,
        end_date_time=None, txn_type=None
    ) -> dict:
        sample = {
            "id": "31d51c2d-1f03-47ed-88e1-9119cb5a4a5f",
            "amt": 800,
            "category": "reg",
            "status": "done",
            "payment_method": "WALLET",
            "supplier": "eskom",
            "meter": {
                "meter_no": "02378989876",
                "supply_group_code": "100600",
            },
            "tokens": [{
                "amt": 720, "currency": "ZAR", "units": 720,
                "value": "98508070630619157982", "receipt_no": "0987564321",
            }],
            "resp_date_time": "2025-12-29 16:51:19.684627+02:00",
        }
        return {
            "count": 1,
            "next": None,
            "previous": None,
            "results": [sample],
        }

    def verify_meter(self, meter_no: str) -> dict:
        return {
            "id": "d9650f26-5037-4319-8c42-f27f36855855",
            "message": {
                "flow": "vend-reg",
                "id_type": "5",
                "message_number": 183,
                "message_time": "20241116184733",
            },
            "meter_detail": {
                "algo_tech": "07",
                "key_rev_no": "1",
                "meter_no": meter_no,
                "supply_group_code": "100600",
                "tariff_index": "07",
                "token_tech": "02",
            },
            "supplier": "eskom",
        }

    def confirm_customer(self, meter_no: str) -> dict:
        return {
            "id": "d9650f26-5037-4319-8c42-f27f36855855",
            "message": {
                "flow": "vend-reg",
                "id_type": "5",
                "message_number": 183,
                "message_time": "20241116184733",
            },
            "customer_details": [{
                "customer_details": {
                    "account_no": "12345678901",
                    "address": "11 Foo Lane, Johannesburg, 1700",
                    "can_vend": True,
                    "days_since_last_purchase": 10,
                    "has_fbe_due": False,
                    "max_vend_config": {"amt": 5000, "currency": "ZAR"},
                    "min_vend_config": {"amt": 10, "currency": "ZAR"},
                    "name": "Foo Bar",
                },
                "meter": {"meter_no": meter_no, "supply_group_code": "100600"},
            }],
            "supplier": "ravasvend",
        }

    def validate_purchase(self, amount: float, meter_no: str) -> dict:
        if amount <= 0:
            raise ValueError("amount must be positive")
        details = self.confirm_customer(meter_no)["customer_details"][0][
            "customer_details"
        ]
        min_amt = details["min_vend_config"]["amt"]
        max_amt = details["max_vend_config"]["amt"]
        if not (min_amt <= amount <= max_amt):
            return {
                "approved": False,
                "reason": "outside vend bounds",
                "balance": None,
                "bounds": {"min": min_amt, "max": max_amt},
            }
        balance = self.get_wallet_balance()["balance"]
        if balance < amount:
            return {"approved": False, "reason": "insufficient balance",
                    "balance": balance,
                    "bounds": {"min": min_amt, "max": max_amt}}
        return {"approved": True, "reason": "ok", "balance": balance,
                "bounds": {"min": min_amt, "max": max_amt}}

    def purchase_electricity(
        self, amount: float, meter_no: str, merchant_id: str
    ) -> dict:
        if amount <= 0:
            raise ValueError("amount must be positive")
        if not meter_no.isdigit() or len(meter_no) != 11:
            raise ValueError("meter_no must be exactly 11 digits")
        return {
            "id": str(uuid.uuid4()),
            "amt": amount,
            "category": "reg",
            "charges": [],
            "payment_method": "WALLET",
            "status": "done",
            "supplier": "eskom",
            "tokens": [{
                "amt": amount, "currency": "ZAR", "desc": "Normal Sale",
                "receipt_no": "0987564321", "tariff_name": "HomeLight 1 (60A)",
                "tariff_desc": "1.00 ZAR", "type": 1, "unit_type": "ZAR",
                "units": amount, "value": "98508070630619157982",
            }],
            "meter": {"meter_no": meter_no, "supply_group_code": "100600"},
            "resp_date_time": "2025-12-29 16:51:19.684627+02:00",
            "message": {
                "flow": "vend-reg", "id_type": 7,
                "message_number": 411677,
                "message_time": "20251229165119",
            },
            "merchant_id": merchant_id,
            "user_id": "mock-user-id",
        }

    def claim_fbe(self, merchant_id: str, meter_no: str) -> dict:
        if not meter_no.isdigit() or len(meter_no) != 11:
            raise ValueError("meter_no must be exactly 11 digits")
        return {
            "id": str(uuid.uuid4()),
            "merchant_id": merchant_id,
            "amt": 0,
            "category": "fbe",
            "status": "done",
            "supplier": "eskom",
            "payment_method": "WALLET",
            "tokens": [{
                "amt": "0.00", "currency": "ZAR", "units": "50.00",
                "value": "56493153725450313471", "receipt_no": "0987564321",
                "tariff_name": "HomeLight 1 (60A)",
                "tariff_desc": "Free Basic",
            }],
            "resp_date_time": "2025-12-29 16:51:19.684627+02:00",
            "message": {
                "flow": "vend-fbe",
                "id_type": 7,
                "message_number": 411678,
                "message_time": "20251229165119",
            },
        }

    def track_vend(self, merchant_id: str) -> dict:
        return {"merchant_id": merchant_id, "status": "done"}
