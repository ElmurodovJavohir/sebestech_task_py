import ssl
import httpx

from .config import Config
from .logger import PaymentLogger, mask_card_token
from .result import PaymentStatus, Result

# 5xx = we dont know if charge went through
_AMBIGUOUS_HTTP_STATUSES = frozenset({500, 502, 503, 504})
_AUTH_ERROR_STATUSES = frozenset({401, 403})
_PROVIDER_ERROR_STATUSES = frozenset({400, 404, 429})


class ProviderClient:
    def __init__(self, config: Config):
        self.config = config
        self._logger = PaymentLogger()

    def charge(
        self, *, amount, currency, card_token, merchant_id, order_id, request_id
    ):
        """Call the provider. Returns Result, never raises."""
        ctx = dict(merchant_id=merchant_id, order_id=order_id, request_id=request_id)

        self._logger.info(
            "payment.provider_request",
            amount=amount,
            currency=currency,
            masked_card_token=mask_card_token(card_token),
            **ctx,
        )

        try:
            response = self._http_post(
                amount, currency, card_token, merchant_id, order_id, request_id
            )
        except httpx.ConnectTimeout as exc:
            self._logger.error(
                "payment.network_error",
                error_type="ConnectTimeout",
                detail=str(exc),
                **ctx,
            )
            return Result(
                status=PaymentStatus.NETWORK_ERROR,
                merchant_id=merchant_id,
                order_id=order_id,
            )
        except httpx.ReadTimeout as exc:
            # dangerous - we dont know if money moved
            self._logger.critical(
                "payment.timeout_ambiguous",
                error_type="ReadTimeout",
                detail=str(exc),
                action_required="manual_reconciliation",
                **ctx,
            )
            return Result(
                status=PaymentStatus.TIMEOUT_AMBIGUOUS,
                merchant_id=merchant_id,
                order_id=order_id,
            )
        except httpx.ConnectError as exc:
            self._logger.error(
                "payment.network_error",
                error_type="ConnectError",
                detail=str(exc),
                **ctx,
            )
            return Result(
                status=PaymentStatus.NETWORK_ERROR,
                merchant_id=merchant_id,
                order_id=order_id,
            )
        except ssl.SSLError as exc:
            self._logger.error(
                "payment.network_error", error_type="SSLError", detail=str(exc), **ctx
            )
            return Result(
                status=PaymentStatus.NETWORK_ERROR,
                merchant_id=merchant_id,
                order_id=order_id,
            )
        except Exception as exc:
            self._logger.error(
                "payment.provider_error",
                error_type=type(exc).__name__,
                detail=str(exc),
                **ctx,
            )
            return Result(
                status=PaymentStatus.PROVIDER_ERROR,
                merchant_id=merchant_id,
                order_id=order_id,
            )

        self._logger.info(
            "payment.provider_response",
            http_status=response.status_code,
            **ctx,
        )

        return self._parse_response(
            response, amount, currency, merchant_id, order_id, request_id
        )

    def _http_post(
        self, amount, currency, card_token, merchant_id, order_id, request_id
    ):
        timeout = httpx.Timeout(
            connect=self.config.connect_timeout,
            read=self.config.read_timeout,
            write=5.0,
            pool=5.0,
        )
        headers = {
            "Authorization": f"Bearer {self.config.bearer_token}",
            "Content-Type": "application/json",
            "X-Request-Id": request_id,
            "Idempotency-Key": f"{merchant_id}:{order_id}",
        }
        payload = {"amount": amount, "currency": currency, "card_token": card_token}

        with httpx.Client(timeout=timeout) as client:
            return client.post(
                f"{self.config.provider_base_url}/charges",
                headers=headers,
                json=payload,
            )

    def _parse_response(
        self, response, amount, currency, merchant_id, order_id, request_id
    ):
        ctx = dict(merchant_id=merchant_id, order_id=order_id, request_id=request_id)

        if response.status_code == 200:
            return self._handle_200(
                response, amount, currency, merchant_id, order_id, ctx
            )

        if response.status_code == 422:
            return self._handle_422(response, merchant_id, order_id, ctx)

        if response.status_code in _AMBIGUOUS_HTTP_STATUSES:
            self._logger.critical(
                "payment.timeout_ambiguous",
                http_status=response.status_code,
                action_required="manual_reconciliation",
                **ctx,
            )
            return Result(
                status=PaymentStatus.TIMEOUT_AMBIGUOUS,
                merchant_id=merchant_id,
                order_id=order_id,
            )

        if response.status_code in _AUTH_ERROR_STATUSES:
            self._logger.critical(
                "payment.provider_error",
                http_status=response.status_code,
                detail="Authentication failure — check bearer token",
                **ctx,
            )
            return Result(
                status=PaymentStatus.PROVIDER_ERROR,
                merchant_id=merchant_id,
                order_id=order_id,
            )

        if response.status_code in _PROVIDER_ERROR_STATUSES:
            self._logger.error(
                "payment.provider_error",
                http_status=response.status_code,
                raw_body=response.text[:500],
                **ctx,
            )
            return Result(
                status=PaymentStatus.PROVIDER_ERROR,
                merchant_id=merchant_id,
                order_id=order_id,
            )

        # catch-all
        self._logger.error(
            "payment.provider_error",
            http_status=response.status_code,
            raw_body=response.text[:500],
            **ctx,
        )
        return Result(
            status=PaymentStatus.PROVIDER_ERROR,
            merchant_id=merchant_id,
            order_id=order_id,
        )

    def _handle_200(self, response, amount, currency, merchant_id, order_id, ctx):
        try:
            data: dict = response.json()
        except Exception:
            self._logger.error(
                "payment.provider_error",
                detail="malformed_json",
                raw_body=response.text[:500],
                **ctx,
            )
            return Result(
                status=PaymentStatus.PROVIDER_ERROR,
                merchant_id=merchant_id,
                order_id=order_id,
            )

        if not data:
            self._logger.warning(
                "payment.unknown_status", provider_status=None, raw_response=data, **ctx
            )
            return Result(
                status=PaymentStatus.UNKNOWN,
                merchant_id=merchant_id,
                order_id=order_id,
                raw_provider_response=data,
            )

        provider_status = data.get("status")

        if provider_status == "approved":
            return self._handle_approved(
                data, amount, currency, merchant_id, order_id, ctx
            )

        if provider_status == "threeds_required":
            return self._handle_threeds(data, merchant_id, order_id, ctx)

        if provider_status == "error":
            reason = data.get("reason")
            self._logger.info("payment.declined", reason=reason, http_status=200, **ctx)
            return Result(
                status=PaymentStatus.DECLINED,
                merchant_id=merchant_id,
                order_id=order_id,
                decline_reason=reason,
                raw_provider_response=data,
            )

        # unknown status - dont assume success
        self._logger.warning(
            "payment.unknown_status", provider_status=provider_status, **ctx
        )
        return Result(
            status=PaymentStatus.UNKNOWN,
            merchant_id=merchant_id,
            order_id=order_id,
            raw_provider_response=data,
        )

    def _handle_approved(self, data, amount, currency, merchant_id, order_id, ctx):
        provider_amount = data.get("amount")
        provider_currency = data.get("currency")
        amount_ok = provider_amount == amount
        currency_ok = provider_currency == currency

        if not amount_ok or not currency_ok:
            self._logger.critical(
                "payment.amount_mismatch",
                expected_amount=amount,
                provider_amount=provider_amount,
                expected_currency=currency,
                provider_currency=provider_currency,
                action_required="manual_reconciliation",
                **ctx,
            )
            return Result(
                status=PaymentStatus.PROVIDER_ERROR,
                merchant_id=merchant_id,
                order_id=order_id,
                raw_provider_response=data,
            )

        provider_ref = data.get("system_order_ref")
        self._logger.info(
            "payment.approved",
            provider_ref=provider_ref,
            amount=amount,
            currency=currency,
            **ctx,
        )
        return Result(
            status=PaymentStatus.APPROVED,
            merchant_id=merchant_id,
            order_id=order_id,
            amount=amount,
            currency=currency,
            provider_ref=provider_ref,
            raw_provider_response=data,
        )

    def _handle_threeds(self, data, merchant_id, order_id, ctx):
        provider_ref = data.get("system_order_ref")
        threeds_url = data.get("threeds_url")
        self._logger.info("payment.threeds_required", provider_ref=provider_ref, **ctx)
        return Result(
            status=PaymentStatus.THREEDS_REQUIRED,
            merchant_id=merchant_id,
            order_id=order_id,
            provider_ref=provider_ref,
            threeds_url=threeds_url,
            raw_provider_response=data,
        )

    def _handle_422(self, response, merchant_id, order_id, ctx):
        try:
            data: dict = response.json()
            reason = (
                data.get("reason")
                if data.get("status") == "error"
                else data.get("reason")
            )
        except Exception:
            reason = None
            data = {}

        self._logger.info("payment.declined", reason=reason, http_status=422, **ctx)
        return Result(
            status=PaymentStatus.DECLINED,
            merchant_id=merchant_id,
            order_id=order_id,
            decline_reason=reason,
            raw_provider_response=data or None,
        )
