# tests for charge service
import logging
import httpx
import pytest
from payment_engine.result import PaymentStatus
from .conftest import PROVIDER_URL


class TestApprovedPayment:
    def test_approved(self, respx_mock, service, valid_params, approved_response_body):
        respx_mock.post(PROVIDER_URL).mock(
            return_value=httpx.Response(200, json=approved_response_body)
        )
        result = service.call(valid_params)
        assert result.status == PaymentStatus.APPROVED
        assert result.provider_ref == "ord_98f7a6b5c4d3"
        assert result.amount == 1500


class TestThreeDS:
    def test_threeds_required(self, respx_mock, service, valid_params):
        body = {
            "status": "threeds_required",
            "system_order_ref": "ord_11e2f3a4b5c6",
            "amount": 1500,
            "currency": "EUR",
            "threeds_url": "https://provider.example/3ds/abc123",
        }
        respx_mock.post(PROVIDER_URL).mock(return_value=httpx.Response(200, json=body))
        result = service.call(valid_params)
        assert result.status == PaymentStatus.THREEDS_REQUIRED
        assert result.threeds_url == "https://provider.example/3ds/abc123"


class TestDeclined:
    def test_422_declined(self, respx_mock, service, valid_params):
        body = {"status": "error", "reason": "card_declined"}
        respx_mock.post(PROVIDER_URL).mock(return_value=httpx.Response(422, json=body))
        result = service.call(valid_params)
        assert result.status == PaymentStatus.DECLINED
        assert result.decline_reason == "card_declined"


class TestTimeouts:
    def test_read_timeout_is_ambiguous(self, respx_mock, service, valid_params):
        # this is the dangerous case - we dont know if charge went through
        respx_mock.post(PROVIDER_URL).mock(side_effect=httpx.ReadTimeout("timeout"))
        result = service.call(valid_params)
        assert result.status == PaymentStatus.TIMEOUT_AMBIGUOUS

    def test_connect_timeout_is_safe(self, respx_mock, service, valid_params):
        # never reached provider so safe to retry
        respx_mock.post(PROVIDER_URL).mock(side_effect=httpx.ConnectTimeout("timeout"))
        result = service.call(valid_params)
        assert result.status == PaymentStatus.NETWORK_ERROR


class TestIdempotency:
    def test_second_call_cached(
        self, respx_mock, service, valid_params, approved_response_body
    ):
        route = respx_mock.post(PROVIDER_URL).mock(
            return_value=httpx.Response(200, json=approved_response_body)
        )
        service.call(valid_params)
        result2 = service.call(valid_params)
        assert result2.idempotent is True
        assert route.call_count == 1  # only hit provider once

    def test_stuck_in_flight(self, respx_mock, service, valid_params):
        # simulate crash - entry marked but no result
        service._idempotency.mark_in_flight(
            valid_params["merchant_id"], valid_params["order_id"]
        )
        result = service.call(valid_params)
        assert result.status == PaymentStatus.DUPLICATE_IN_FLIGHT


class TestAmountMismatch:
    def test_wrong_amount_flagged(self, respx_mock, service, valid_params):
        body = {
            "status": "approved",
            "system_order_ref": "x",
            "amount": 9999,
            "currency": "EUR",
        }
        respx_mock.post(PROVIDER_URL).mock(return_value=httpx.Response(200, json=body))
        result = service.call(valid_params)
        assert result.status == PaymentStatus.PROVIDER_ERROR


class TestUnknownStatus:
    def test_unknown_not_approved(self, respx_mock, service, valid_params):
        body = {
            "status": "pending_review",
            "system_order_ref": "x",
            "amount": 1500,
            "currency": "EUR",
        }
        respx_mock.post(PROVIDER_URL).mock(return_value=httpx.Response(200, json=body))
        result = service.call(valid_params)
        assert result.status == PaymentStatus.UNKNOWN


class TestMisc:
    def test_different_merchants_independent(
        self, respx_mock, service, valid_params, approved_response_body
    ):
        route = respx_mock.post(PROVIDER_URL).mock(
            return_value=httpx.Response(200, json=approved_response_body)
        )
        service.call({**valid_params, "merchant_id": "merchant_A"})
        service.call({**valid_params, "merchant_id": "merchant_B"})
        assert route.call_count == 2

    def test_card_token_masked_in_logs(
        self, respx_mock, service, valid_params, approved_response_body, caplog
    ):
        respx_mock.post(PROVIDER_URL).mock(
            return_value=httpx.Response(200, json=approved_response_body)
        )
        with caplog.at_level(logging.DEBUG, logger="payment_engine"):
            service.call(valid_params)
        for record in caplog.records:
            assert "tok_visa_4242" not in str(record.__dict__)
