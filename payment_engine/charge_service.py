import uuid

from .config import Config
from .idempotency_store import IdempotencyStore
from .logger import PaymentLogger
from .provider_client import ProviderClient
from .request_validator import RequestValidator
from .result import PaymentStatus, Result


class ChargeService:
    """Main entry point for processing charges."""

    def __init__(self, config: Config, provider_client=None, idempotency_store=None):
        self.config = config
        self._provider = provider_client or ProviderClient(config)
        self._idempotency = idempotency_store or IdempotencyStore()
        self._validator = RequestValidator(config)
        self._logger = PaymentLogger()

    def call(self, request_params: dict) -> Result:
        """Process a charge. Returns Result, never raises."""
        request_id = str(uuid.uuid4())

        try:
            return self._process(request_params, request_id)
        except Exception as exc:
            merchant_id = (
                request_params.get("merchant_id")
                if isinstance(request_params, dict)
                else None
            )
            order_id = (
                request_params.get("order_id")
                if isinstance(request_params, dict)
                else None
            )
            self._logger.critical(
                "payment.provider_error",
                error_type=type(exc).__name__,
                detail=str(exc),
                merchant_id=merchant_id,
                order_id=order_id,
                request_id=request_id,
            )
            return Result(
                status=PaymentStatus.PROVIDER_ERROR,
                merchant_id=merchant_id,
                order_id=order_id,
            )

    def _process(self, request_params: dict, request_id: str) -> Result:
        validation_error = self._validator.validate(request_params)
        if validation_error is not None:
            self._logger.warning(
                "payment.validation_failed",
                errors=validation_error.errors,
                merchant_id=validation_error.merchant_id,
                order_id=validation_error.order_id,
                request_id=request_id,
            )
            return validation_error

        merchant_id: str = request_params["merchant_id"]
        order_id: str = request_params["order_id"]
        ctx = dict(merchant_id=merchant_id, order_id=order_id, request_id=request_id)

        state, cached = self._idempotency.check(merchant_id, order_id)

        if state == "completed" and cached is not None:
            self._logger.info("payment.idempotent_hit", **ctx)
            return Result(
                status=cached.status,
                merchant_id=cached.merchant_id,
                order_id=cached.order_id,
                amount=cached.amount,
                currency=cached.currency,
                provider_ref=cached.provider_ref,
                threeds_url=cached.threeds_url,
                decline_reason=cached.decline_reason,
                errors=list(cached.errors),
                idempotent=True,
                raw_provider_response=cached.raw_provider_response,
            )

        if state == "in_flight":
            # stuck in_flight means something crashed before
            self._logger.critical(
                "payment.provider_error",
                detail="in_flight with no result - possible crash",
                action_required="manual_reconciliation",
                **ctx,
            )
            return Result(
                status=PaymentStatus.DUPLICATE_IN_FLIGHT,
                merchant_id=merchant_id,
                order_id=order_id,
            )

        self._idempotency.mark_in_flight(merchant_id, order_id)

        result = self._provider.charge(
            amount=request_params["amount"],
            currency=request_params["currency"],
            card_token=request_params["card_token"],
            merchant_id=merchant_id,
            order_id=order_id,
            request_id=request_id,
        )

        self._idempotency.store_result(merchant_id, order_id, result)
        return result


__all__ = ["ChargeService"]
