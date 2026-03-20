"""Unit tests for ProviderClient HTTP layer.

These tests verify that every documented (and undocumented) provider response
is correctly mapped to a Result. HTTP calls are intercepted by respx_mock.
"""

import httpx
import pytest
import respx

from payment_engine.result import PaymentStatus

from .conftest import PROVIDER_URL

# ---------------------------------------------------------------------------
# Shared call helper
# ---------------------------------------------------------------------------

_CALL_KWARGS = dict(
    amount=1500,
    currency="EUR",
    card_token="tok_visa_4242",
    merchant_id="merchant_42",
    order_id="ord_abc123",
    request_id="req-test-uuid",
)


def _charge(provider_client):
    """Convenience wrapper around provider_client.charge() with standard params."""
    return provider_client.charge(**_CALL_KWARGS)


# ---------------------------------------------------------------------------
# Happy path — 200 approved
# ---------------------------------------------------------------------------

class TestApproved200:
    def test_status_is_approved(self, respx_mock, provider_client):
        respx_mock.post(PROVIDER_URL).mock(return_value=httpx.Response(200, json={
            "status": "approved",
            "system_order_ref": "ord_abc",
            "amount": 1500,
            "currency": "EUR",
        }))
        result = _charge(provider_client)
        assert result.status == PaymentStatus.APPROVED

    def test_provider_ref_captured_on_approved(self, respx_mock, provider_client):
        respx_mock.post(PROVIDER_URL).mock(return_value=httpx.Response(200, json={
            "status": "approved",
            "system_order_ref": "ord_ref_xyz",
            "amount": 1500,
            "currency": "EUR",
        }))
        result = _charge(provider_client)
        assert result.provider_ref == "ord_ref_xyz"


# ---------------------------------------------------------------------------
# TestProviderEdgeCases
# ---------------------------------------------------------------------------

class TestProviderEdgeCases:
    """Edge cases a senior engineer would anticipate from an unreliable provider."""

    # ---- 5xx → timeout_ambiguous (money state unknown) ----

    def test_http_500_returns_timeout_ambiguous(self, respx_mock, provider_client):
        respx_mock.post(PROVIDER_URL).mock(return_value=httpx.Response(500, text="Internal Server Error"))
        result = _charge(provider_client)
        assert result.status == PaymentStatus.TIMEOUT_AMBIGUOUS

    def test_http_502_returns_timeout_ambiguous(self, respx_mock, provider_client):
        respx_mock.post(PROVIDER_URL).mock(return_value=httpx.Response(502, text="Bad Gateway"))
        result = _charge(provider_client)
        assert result.status == PaymentStatus.TIMEOUT_AMBIGUOUS

    def test_http_503_returns_timeout_ambiguous(self, respx_mock, provider_client):
        respx_mock.post(PROVIDER_URL).mock(return_value=httpx.Response(503, text="Service Unavailable"))
        result = _charge(provider_client)
        assert result.status == PaymentStatus.TIMEOUT_AMBIGUOUS

    def test_http_504_returns_timeout_ambiguous(self, respx_mock, provider_client):
        respx_mock.post(PROVIDER_URL).mock(return_value=httpx.Response(504, text="Gateway Timeout"))
        result = _charge(provider_client)
        assert result.status == PaymentStatus.TIMEOUT_AMBIGUOUS

    # ---- Auth errors → provider_error ----

    def test_http_401_returns_provider_error(self, respx_mock, provider_client):
        respx_mock.post(PROVIDER_URL).mock(return_value=httpx.Response(401, text="Unauthorized"))
        result = _charge(provider_client)
        assert result.status == PaymentStatus.PROVIDER_ERROR

    def test_http_403_returns_provider_error(self, respx_mock, provider_client):
        respx_mock.post(PROVIDER_URL).mock(return_value=httpx.Response(403, text="Forbidden"))
        result = _charge(provider_client)
        assert result.status == PaymentStatus.PROVIDER_ERROR

    # ---- Rate limiting → provider_error (no retry) ----

    def test_http_429_returns_provider_error_no_retry(self, respx_mock, provider_client):
        route = respx_mock.post(PROVIDER_URL).mock(
            return_value=httpx.Response(429, text="Too Many Requests")
        )
        result = _charge(provider_client)
        assert result.status == PaymentStatus.PROVIDER_ERROR
        assert route.call_count == 1  # must not retry

    # ---- Malformed / empty responses ----

    def test_malformed_json_response(self, respx_mock, provider_client):
        """Provider returns 200 with non-JSON body."""
        respx_mock.post(PROVIDER_URL).mock(
            return_value=httpx.Response(200, text="not json at all {{}}!!")
        )
        result = _charge(provider_client)
        assert result.status == PaymentStatus.PROVIDER_ERROR

    def test_empty_response_body(self, respx_mock, provider_client):
        """Provider returns 200 with empty body."""
        respx_mock.post(PROVIDER_URL).mock(
            return_value=httpx.Response(200, text="")
        )
        result = _charge(provider_client)
        # Empty body is unparseable JSON → provider_error
        assert result.status == PaymentStatus.PROVIDER_ERROR

    def test_http_200_empty_json_object(self, respx_mock, provider_client):
        """Provider returns 200 with {} — no status field. Must not be treated as approved."""
        respx_mock.post(PROVIDER_URL).mock(return_value=httpx.Response(200, json={}))
        result = _charge(provider_client)
        assert result.status == PaymentStatus.UNKNOWN

    def test_http_200_with_status_error(self, respx_mock, provider_client):
        """Provider returns 200 but status is 'error' — treat as declined, not approved."""
        respx_mock.post(PROVIDER_URL).mock(return_value=httpx.Response(200, json={
            "status": "error",
            "reason": "insufficient_funds",
        }))
        result = _charge(provider_client)
        assert result.status == PaymentStatus.DECLINED
        assert result.decline_reason == "insufficient_funds"

    # ---- Network failures ----

    def test_connection_refused(self, respx_mock, provider_client):
        """httpx.ConnectError (e.g., connection refused or DNS failure)."""
        respx_mock.post(PROVIDER_URL).mock(side_effect=httpx.ConnectError("Connection refused"))
        result = _charge(provider_client)
        assert result.status == PaymentStatus.NETWORK_ERROR

    def test_read_timeout_is_ambiguous(self, respx_mock, provider_client):
        """httpx.ReadTimeout: request may have been processed — ambiguous."""
        respx_mock.post(PROVIDER_URL).mock(side_effect=httpx.ReadTimeout("Read timeout"))
        result = _charge(provider_client)
        assert result.status == PaymentStatus.TIMEOUT_AMBIGUOUS

    def test_connect_timeout_is_network_error(self, respx_mock, provider_client):
        """httpx.ConnectTimeout: never reached provider — safe."""
        respx_mock.post(PROVIDER_URL).mock(side_effect=httpx.ConnectTimeout("Connect timeout"))
        result = _charge(provider_client)
        assert result.status == PaymentStatus.NETWORK_ERROR

    # ---- Idempotency key for different merchants with same order_id ----

    def test_different_merchant_same_order_id(self, respx_mock, config):
        """merchant_A/ord_1 and merchant_B/ord_1 use different idempotency keys."""
        from payment_engine.provider_client import ProviderClient

        client = ProviderClient(config)
        approved_body = {
            "status": "approved",
            "system_order_ref": "ord_ok",
            "amount": 1500,
            "currency": "EUR",
        }
        route = respx_mock.post(PROVIDER_URL).mock(return_value=httpx.Response(200, json=approved_body))

        result_a = client.charge(
            amount=1500, currency="EUR", card_token="tok_visa_4242",
            merchant_id="merchant_A", order_id="ord_shared", request_id="req-a",
        )
        result_b = client.charge(
            amount=1500, currency="EUR", card_token="tok_visa_4242",
            merchant_id="merchant_B", order_id="ord_shared", request_id="req-b",
        )

        assert result_a.status == PaymentStatus.APPROVED
        assert result_b.status == PaymentStatus.APPROVED
        # Both must hit the provider independently (ProviderClient has no idempotency store)
        assert route.call_count == 2

    # ---- Amount / currency integrity check ----

    def test_amount_mismatch_is_flagged(self, respx_mock, provider_client):
        respx_mock.post(PROVIDER_URL).mock(return_value=httpx.Response(200, json={
            "status": "approved",
            "system_order_ref": "ord_bad",
            "amount": 9999,  # we sent 1500
            "currency": "EUR",
        }))
        result = _charge(provider_client)
        assert result.status == PaymentStatus.PROVIDER_ERROR

    def test_currency_mismatch_is_flagged(self, respx_mock, provider_client):
        respx_mock.post(PROVIDER_URL).mock(return_value=httpx.Response(200, json={
            "status": "approved",
            "system_order_ref": "ord_bad_cur",
            "amount": 1500,
            "currency": "USD",  # we sent EUR
        }))
        result = _charge(provider_client)
        assert result.status == PaymentStatus.PROVIDER_ERROR

    # ---- 422 unexpected format ----

    def test_http_422_unexpected_body_still_declined(self, respx_mock, provider_client):
        """422 with unexpected body format → still declined, no reason."""
        respx_mock.post(PROVIDER_URL).mock(return_value=httpx.Response(
            422, json={"message": "validation failed", "code": 42}
        ))
        result = _charge(provider_client)
        assert result.status == PaymentStatus.DECLINED

    def test_http_400_returns_provider_error(self, respx_mock, provider_client):
        respx_mock.post(PROVIDER_URL).mock(return_value=httpx.Response(400, text="Bad Request"))
        result = _charge(provider_client)
        assert result.status == PaymentStatus.PROVIDER_ERROR
