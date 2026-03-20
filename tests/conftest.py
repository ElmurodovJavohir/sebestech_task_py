"""Shared pytest fixtures for the payment engine test suite."""

import pytest

from payment_engine.charge_service import ChargeService
from payment_engine.config import Config
from payment_engine.idempotency_store import IdempotencyStore
from payment_engine.provider_client import ProviderClient

PROVIDER_URL = "https://api.paymentprovider.com/charges"


@pytest.fixture
def config() -> Config:
    """Minimal config for tests — uses a fake bearer token."""
    return Config(bearer_token="test_bearer_token")


@pytest.fixture
def idempotency_store() -> IdempotencyStore:
    """Fresh idempotency store for each test."""
    return IdempotencyStore()


@pytest.fixture
def provider_client(config: Config) -> ProviderClient:
    """ProviderClient wired to the test config."""
    return ProviderClient(config)


@pytest.fixture
def service(config: Config, idempotency_store: IdempotencyStore) -> ChargeService:
    """ChargeService with a fresh idempotency store and test config."""
    return ChargeService(config=config, idempotency_store=idempotency_store)


@pytest.fixture
def valid_params() -> dict:
    """A complete, valid set of charge request parameters."""
    return {
        "merchant_id": "merchant_42",
        "order_id": "ord_abc123",
        "amount": 1500,
        "currency": "EUR",
        "card_token": "tok_visa_4242",
    }


@pytest.fixture
def approved_response_body() -> dict:
    """Standard provider-approved response body matching valid_params."""
    return {
        "status": "approved",
        "system_order_ref": "ord_98f7a6b5c4d3",
        "amount": 1500,
        "currency": "EUR",
    }
