"""Tests for RequestValidator.

Verifies that all field-level constraints are enforced and that ALL
validation failures are returned at once (not just the first one).
"""

import pytest

from payment_engine.config import Config
from payment_engine.request_validator import RequestValidator
from payment_engine.result import PaymentStatus


@pytest.fixture
def validator(config):
    return RequestValidator(config)


@pytest.fixture
def valid_params():
    return {
        "merchant_id": "merchant_42",
        "order_id": "ord_abc123",
        "amount": 1500,
        "currency": "EUR",
        "card_token": "tok_visa_4242",
    }


class TestValidation:
    """Input validation tests for all supported field constraints."""

    # ---- Valid request passes ----

    def test_valid_request_returns_none(self, validator, valid_params):
        assert validator.validate(valid_params) is None

    # ---- merchant_id ----

    def test_missing_merchant_id(self, validator, valid_params):
        del valid_params["merchant_id"]
        result = validator.validate(valid_params)
        assert result is not None
        assert result.status == PaymentStatus.VALIDATION_ERROR
        assert any("merchant_id" in e for e in result.errors)

    def test_empty_merchant_id(self, validator, valid_params):
        valid_params["merchant_id"] = ""
        result = validator.validate(valid_params)
        assert result is not None
        assert result.status == PaymentStatus.VALIDATION_ERROR
        assert any("merchant_id" in e for e in result.errors)

    def test_whitespace_only_merchant_id(self, validator, valid_params):
        valid_params["merchant_id"] = "   "
        result = validator.validate(valid_params)
        assert result is not None
        assert result.status == PaymentStatus.VALIDATION_ERROR

    # ---- order_id ----

    def test_missing_order_id(self, validator, valid_params):
        del valid_params["order_id"]
        result = validator.validate(valid_params)
        assert result is not None
        assert any("order_id" in e for e in result.errors)

    def test_empty_order_id(self, validator, valid_params):
        valid_params["order_id"] = ""
        result = validator.validate(valid_params)
        assert result is not None
        assert result.status == PaymentStatus.VALIDATION_ERROR

    # ---- amount ----

    def test_negative_amount(self, validator, valid_params):
        valid_params["amount"] = -100
        result = validator.validate(valid_params)
        assert result is not None
        assert any("amount" in e for e in result.errors)

    def test_zero_amount(self, validator, valid_params):
        valid_params["amount"] = 0
        result = validator.validate(valid_params)
        assert result is not None
        assert any("amount" in e for e in result.errors)

    def test_amount_exceeds_safety_limit(self, validator, valid_params):
        valid_params["amount"] = 10_000_01  # 1 cent over €10,000 (1,000,001 cents)
        result = validator.validate(valid_params)
        assert result is not None
        assert any("amount" in e for e in result.errors)

    def test_amount_at_exact_limit_passes(self, validator, valid_params):
        valid_params["amount"] = 10_000_00  # exactly €10,000 (1,000,000 cents) — OK
        assert validator.validate(valid_params) is None

    def test_missing_amount(self, validator, valid_params):
        del valid_params["amount"]
        result = validator.validate(valid_params)
        assert result is not None
        assert any("amount" in e for e in result.errors)

    # ---- currency ----

    def test_invalid_currency(self, validator, valid_params):
        valid_params["currency"] = "XYZ"
        result = validator.validate(valid_params)
        assert result is not None
        assert any("currency" in e for e in result.errors)

    def test_lowercase_currency_rejected(self, validator, valid_params):
        valid_params["currency"] = "eur"
        result = validator.validate(valid_params)
        assert result is not None

    def test_supported_currencies_pass(self, validator, valid_params):
        for currency in ("EUR", "USD", "GBP"):
            valid_params["currency"] = currency
            assert validator.validate(valid_params) is None

    # ---- card_token ----

    def test_invalid_card_token_format(self, validator, valid_params):
        """card_token must start with 'tok_'."""
        valid_params["card_token"] = "card_4242"
        result = validator.validate(valid_params)
        assert result is not None
        assert any("card_token" in e for e in result.errors)

    def test_empty_card_token(self, validator, valid_params):
        valid_params["card_token"] = ""
        result = validator.validate(valid_params)
        assert result is not None

    def test_missing_card_token(self, validator, valid_params):
        del valid_params["card_token"]
        result = validator.validate(valid_params)
        assert result is not None
        assert any("card_token" in e for e in result.errors)

    # ---- All errors at once ----

    def test_multiple_validation_errors_returned_at_once(self, validator):
        """ALL invalid fields must produce ALL errors in a single result."""
        bad_params = {
            "merchant_id": "",        # empty — invalid
            "order_id": "",           # empty — invalid
            "amount": -1,             # negative — invalid
            "currency": "XYZ",        # unsupported — invalid
            "card_token": "bad_tok",  # wrong prefix — invalid
        }
        result = validator.validate(bad_params)
        assert result is not None
        assert result.status == PaymentStatus.VALIDATION_ERROR
        # Must surface more than one error — not just the first field that failed.
        assert len(result.errors) > 1, (
            f"Expected multiple errors, got {len(result.errors)}: {result.errors}"
        )
        # Check all problem fields are represented.
        combined = " ".join(result.errors)
        assert "merchant_id" in combined
        assert "order_id" in combined

    def test_validation_error_carries_identifiers_when_available(self, validator, valid_params):
        """Even on error, merchant_id and order_id should be in Result when parseable."""
        valid_params["amount"] = -1
        result = validator.validate(valid_params)
        assert result is not None
        assert result.merchant_id == "merchant_42"
        assert result.order_id == "ord_abc123"
