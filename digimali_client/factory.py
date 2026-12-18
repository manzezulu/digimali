import os

from .client import DigiMaliClient
from .mock import MockDigiMaliClient


def get_client() -> DigiMaliClient:
    if os.environ.get("DIGIMALI_ENV") == "mock":
        return MockDigiMaliClient()
    return DigiMaliClient(
        base_url=os.environ["DIGIMALI_API_URL"],
        api_key=os.environ["DIGIMALI_API_KEY"],
    )
