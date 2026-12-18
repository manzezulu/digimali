import os


def test_dev_endpoint_is_configured():
    assert os.environ.get("DIGIMALI_API_URL", "").startswith(
        "https://stage-api.digimali.co.za"
    ) or os.environ.get("DIGIMALI_ENV") == "mock"
