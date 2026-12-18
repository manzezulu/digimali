from unittest.mock import patch
import pytest  # type: ignore[import-not-found]

from digimali_client.client import (
    DigiMaliClient,
    DigiMaliError,
    DigiMaliInsufficientBalance,
)


# ------------------------------------------------------------ profile
@patch("digimali_client.client.requests.post")
def test_get_merchant_profile_posts_credentials(mock_post):
    mock_post.return_value.status_code = 200
    mock_post.return_value.content = b'{"email": "t@e.com"}'
    mock_post.return_value.json.return_value = {
        "email": "t@e.com",
        "wallets": [{"id": "w1"}],
    }

    client = DigiMaliClient("https://stage-api.digimali.co.za", "tk-test")
    result = client.get_merchant_profile(email="t@e.com", password="pw")

    assert result["email"] == "t@e.com"
    _, kwargs = mock_post.call_args
    assert kwargs["json"] == {"email": "t@e.com", "password": "pw"}
    assert "Authorization" not in kwargs["headers"]


@patch("digimali_client.client.requests.post")
def test_get_merchant_profile_uses_env_defaults(mock_post, monkeypatch):
    monkeypatch.setenv("DIGIMALI_EMAIL", "env@e.com")
    monkeypatch.setenv("DIGIMALI_PASSWORD", "envpw")
    mock_post.return_value.status_code = 200
    mock_post.return_value.content = b'{"email": "env@e.com"}'
    mock_post.return_value.json.return_value = {"email": "env@e.com"}

    client = DigiMaliClient("https://stage-api.digimali.co.za", "tk-test")
    client.get_merchant_profile()
    _, kwargs = mock_post.call_args
    assert kwargs["json"] == {"email": "env@e.com", "password": "envpw"}


# ------------------------------------------------------------ balance
@patch("digimali_client.client.requests.Session.request")
def test_get_wallet_balance_parses_response(mock_request):
    mock_request.return_value.status_code = 200
    mock_request.return_value.content = b'{"balance": 18954.55}'
    mock_request.return_value.json.return_value = {
        "balance": 18954.55,
        "last_updated_time": "2025-05-15T16:25:00+02:00",
        "opening_balance": 20876.29,
        "threshold": 0,
    }
    client = DigiMaliClient("https://stage-api.digimali.co.za", "tk-test")
    result = client.get_wallet_balance()
    assert result["balance"] == 18954.55
    assert client.session.headers["Authorization"] == "Token tk-test"
    mock_request.assert_called_once()


@patch("digimali_client.client.requests.Session.request")
def test_get_wallet_balance_404(mock_request):
    mock_request.return_value.status_code = 404
    mock_request.return_value.text = "Wallet or balance not found"
    mock_request.return_value.content = b"error"
    client = DigiMaliClient("https://stage-api.digimali.co.za", "tk-test")
    with pytest.raises(DigiMaliError, match="404"):
        client.get_wallet_balance()


# ------------------------------------------------------------ transactions
@patch("digimali_client.client.requests.Session.request")
def test_get_electricity_transactions_parses_response(mock_request):
    mock_request.return_value.status_code = 200
    mock_request.return_value.content = b'{"count": 1, "results": []}'
    mock_request.return_value.json.return_value = {"count": 1, "results": []}
    client = DigiMaliClient("https://stage-api.digimali.co.za", "tk-test")
    result = client.get_electricity_transactions(page=0, page_size=5)
    assert result["count"] == 1


@patch("digimali_client.client.requests.Session.request")
def test_transactions_query_params(mock_request):
    mock_request.return_value.status_code = 200
    mock_request.return_value.content = b'{"count": 0, "results": []}'
    mock_request.return_value.json.return_value = {"count": 0, "results": []}

    client = DigiMaliClient("https://stage-api.digimali.co.za", "tk-test")
    client.get_electricity_transactions(page=1, page_size=10, txn_type="reg")

    _, kwargs = mock_request.call_args
    params = kwargs["params"]
    assert params["page"] == 1
    assert params["page_size"] == 10
    assert params["type"] == "reg"
    # Default 30-day window must be present (DigiMali requires date OR start+end)
    assert "start_date_time" in params
    assert "end_date_time" in params
    assert params["start_date_time"] < params["end_date_time"]


@patch("digimali_client.client.requests.Session.request")
def test_204_returns_empty_structure(mock_request):
    mock_request.return_value.status_code = 204
    mock_request.return_value.content = b""
    client = DigiMaliClient("https://stage-api.digimali.co.za", "tk-test")
    result = client.get_electricity_transactions()
    assert result == {
        "count": 0,
        "next": None,
        "previous": None,
        "results": [],
    }


@patch("digimali_client.client.requests.Session.request")
def test_403_raises_error(mock_request):
    mock_request.return_value.status_code = 403
    mock_request.return_value.text = "Account not verified"
    mock_request.return_value.content = b"error"
    client = DigiMaliClient("https://stage-api.digimali.co.za", "tk-test")
    with pytest.raises(DigiMaliError, match="403"):
        client.get_electricity_transactions()


# ------------------------------------------------------------ verify meter
@patch("digimali_client.client.requests.Session.request")
def test_verify_meter(mock_request):
    mock_request.return_value.status_code = 200
    mock_request.return_value.content = b'{"id": "x", "supplier": "eskom"}'
    mock_request.return_value.json.return_value = {
        "id": "x", "supplier": "eskom"
    }
    client = DigiMaliClient(
        "https://stage-api.digimali.co.za", "tk-test"
    )
    result = client.verify_meter("02378989876")
    assert result["supplier"] == "eskom"


def test_verify_meter_rejects_wrong_length():
    client = DigiMaliClient("https://stage-api.digimali.co.za", "tk-test")
    with pytest.raises(ValueError, match="11 digits"):
        client.verify_meter("123")


# ------------------------------------------------------------ confirm customer
@patch("digimali_client.client.requests.Session.request")
def test_confirm_customer(mock_request):
    mock_request.return_value.status_code = 200
    mock_request.return_value.content = b'{"customer_details": []}'
    mock_request.return_value.json.return_value = {
        "customer_details": [],
        "supplier": "ravasvend",
    }
    client = DigiMaliClient("https://stage-api.digimali.co.za", "tk-test")
    result = client.confirm_customer("02378989876")
    assert result["supplier"] == "ravasvend"


def test_confirm_customer_rejects_wrong_length():
    client = DigiMaliClient("https://stage-api.digimali.co.za", "tk-test")
    with pytest.raises(ValueError, match="11 digits"):
        client.confirm_customer("123")


# ------------------------------------------validate purchase
@patch("digimali_client.client.requests.Session.request")
def test_validate_purchase_insufficient_balance(mock_request):
    mock_request.side_effect = [
        type(
            "R",
            (),
            {
                "status_code": 200,
                "content": b"{}",
                "json": lambda s: {
                    "customer_details": [{
                        "customer_details": {
                            "can_vend": True,
                            "min_vend_config": {"amt": 10},
                            "max_vend_config": {"amt": 5000},
                        }
                    }],
                    "supplier": "eskom",
                },
            },
        )(),
        type(
            "R",
            (),
            {
                "status_code": 200,
                "content": b"{}",
                "json": lambda s: {"balance": 100.0},
            },
        )(),
    ]
    client = DigiMaliClient("https://stage-api.digimali.co.za", "tk-test")
    result = client.validate_purchase(500, "02378989876")
    assert result["approved"] is False
    assert "insufficient" in result["reason"]


@patch("digimali_client.client.requests.Session.request")
def test_validate_rejects_outside_vend_bounds(mock_request):
    mock_request.return_value.status_code = 200
    mock_request.return_value.content = b"{}"
    mock_request.return_value.json.return_value = {
        "customer_details": [{"customer_details": {
            "can_vend": True, "min_vend_config": {"amt": 10},
            "max_vend_config": {"amt": 100}}}], "supplier": "eskom",
    }
    client = DigiMaliClient("https://stage-api.digimali.co.za", "tk-test")
    result = client.validate_purchase(500, "02378989876")
    assert result["approved"] is False
    assert "above maximum" in result["reason"]


# ------------------------------------------------------------ purchase
@patch("digimali_client.client.requests.Session.request")
def test_purchase_electricity_posts_expected_body(mock_request):
    mock_request.return_value.status_code = 200
    mock_request.return_value.content = b'{"status": "done"}'
    mock_request.return_value.json.return_value = {
        "id": "31d51c2d-1f03-47ed-88e1-9119cb5a4a5f",
        "amt": 200, "category": "reg", "status": "done",
        "payment_method": "WALLET",
        "tokens": [{"value": "98508070630619157982", "units": 200}],
    }
    client = DigiMaliClient("https://stage-api.digimali.co.za", "tk-test")
    result = client.purchase_electricity(
        200, "02378989876", "109205d9-a125-41ab-b1f6-0f78c74e5a21"
    )
    assert result["status"] == "done"
    _, kwargs = mock_request.call_args
    assert kwargs["json"] == {
        "amt": 200,
        "merchant_id": "109205d9-a125-41ab-b1f6-0f78c74e5a21",
        "meter_no": "02378989876",
    }


def test_purchase_electricity_rejects_bad_input():
    client = DigiMaliClient("https://stage-api.digimali.co.za", "tk-test")
    with pytest.raises(ValueError, match="positive"):
        client.purchase_electricity(0, "02378989876", "mid")
    with pytest.raises(ValueError, match="11 digits"):
        client.purchase_electricity(200, "123", "mid")


@patch("digimali_client.client.requests.Session.request")
def test_purchase_electricity_402_raises_insufficient_balance(mock_request):
    mock_request.return_value.status_code = 402
    mock_request.return_value.text = "Insufficient wallet balance"
    mock_request.return_value.content = b"error"
    client = DigiMaliClient("https://stage-api.digimali.co.za", "tk-test")
    with pytest.raises(DigiMaliInsufficientBalance, match="402"):
        client.purchase_electricity(200, "02378989876", "mid")


# ------------------------------------------------------------ FBE
@patch("digimali_client.client.requests.Session.request")
def test_claim_fbe(mock_request):
    mock_request.return_value.status_code = 200
    mock_request.return_value.content = b'{"category": "fbe"}'
    mock_request.return_value.json.return_value = {
        "category": "fbe", "status": "done"
    }
    client = DigiMaliClient("https://stage-api.digimali.co.za", "tk-test")
    result = client.claim_fbe(
        "109205d9-a125-41ab-b1f6-0f78c74e5a21", "02378989876"
    )
    assert result["category"] == "fbe"
    _, kwargs = mock_request.call_args
    assert kwargs["json"]["meter_no"] == "02378989876"
    assert kwargs["json"]["merchant_id"] == (
        "109205d9-a125-41ab-b1f6-0f78c74e5a21"
    )


def test_claim_fbe_rejects_wrong_length():
    client = DigiMaliClient("https://stage-api.digimali.co.za", "tk-test")
    with pytest.raises(ValueError, match="11 digits"):
        client.claim_fbe("109205d9-a125-41ab-b1f6-0f78c74e5a21", "123")


# ------------------------------------------------------------ track
@patch("digimali_client.client.requests.Session.request")
def test_track_vend(mock_request):
    mock_request.return_value.status_code = 200
    mock_request.return_value.content = b'{"status": "done"}'
    mock_request.return_value.json.return_value = {"status": "done"}
    client = DigiMaliClient("https://stage-api.digimali.co.za", "tk-test")
    result = client.track_vend("109205d9-a125-41ab-b1f6-0f78c74e5a21")
    assert result["status"] == "done"

@patch("digimali_client.client.requests.Session.request")
def test_transactions_explicit_date_overrides_default(mock_request):
    mock_request.return_value.status_code = 200
    mock_request.return_value.content = b'{"count": 0, "results": []}'
    mock_request.return_value.json.return_value = {"count": 0, "results": []}

    client = DigiMaliClient("https://stage-api.digimali.co.za", "tk-test")
    client.get_electricity_transactions(date="2025-03-17")

    _, kwargs = mock_request.call_args
    params = kwargs["params"]
    assert params["date"] == "2025-03-17"
    assert "start_date_time" not in params
    assert "end_date_time" not in params


@patch("digimali_client.client.requests.Session.request")
def test_transactions_explicit_range_used(mock_request):
    mock_request.return_value.status_code = 200
    mock_request.return_value.content = b'{"count": 0, "results": []}'
    mock_request.return_value.json.return_value = {"count": 0, "results": []}

    client = DigiMaliClient("https://stage-api.digimali.co.za", "tk-test")
    client.get_electricity_transactions(
        start_date_time="2025-03-01T00:00:00Z",
        end_date_time="2025-03-31T23:59:59Z",
    )

    _, kwargs = mock_request.call_args
    params = kwargs["params"]
    assert params["start_date_time"] == "2025-03-01T00:00:00Z"
    assert params["end_date_time"] == "2025-03-31T23:59:59Z"
    assert "date" not in params
