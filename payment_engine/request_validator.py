from typing import Literal
from pydantic import BaseModel, ConfigDict, ValidationError, field_validator

from .config import Config
from .result import PaymentStatus, Result

_SupportedCurrency = Literal["EUR", "USD", "GBP"]


class _ChargeRequestSchema(BaseModel):
    model_config = ConfigDict(strict=True)

    merchant_id: str
    order_id: str
    amount: int
    currency: _SupportedCurrency
    card_token: str

    @field_validator("merchant_id", "order_id")
    @classmethod
    def must_not_be_empty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("must not be empty or whitespace")
        return value

    @field_validator("amount")
    @classmethod
    def amount_must_be_positive(cls, value: int) -> int:
        if value <= 0:
            raise ValueError("must be a positive integer (> 0)")
        return value

    @field_validator("card_token")
    @classmethod
    def card_token_format(cls, value: str) -> str:
        if not value.startswith("tok_"):
            raise ValueError("must start with 'tok_'")
        return value


class RequestValidator:
    def __init__(self, config: Config):
        self.config = config

    def validate(self, params: dict):
        """Returns None if valid, or Result with errors."""
        try:
            request = _ChargeRequestSchema.model_validate(params)
        except ValidationError as exc:
            errors = self._format_pydantic_errors(exc)
            return Result(
                status=PaymentStatus.VALIDATION_ERROR,
                merchant_id=(
                    params.get("merchant_id")
                    if isinstance(params.get("merchant_id"), str)
                    else None
                ),
                order_id=(
                    params.get("order_id")
                    if isinstance(params.get("order_id"), str)
                    else None
                ),
                errors=errors,
            )

        # Config-dependent check: upper safety bound (prevents cents/euros confusion).
        if request.amount > self.config.max_amount:
            return Result(
                status=PaymentStatus.VALIDATION_ERROR,
                merchant_id=request.merchant_id,
                order_id=request.order_id,
                errors=[
                    f"amount: must not exceed {self.config.max_amount} "
                    f"(got {request.amount})"
                ],
            )

        return None

    @staticmethod
    def _format_pydantic_errors(exc: ValidationError) -> list[str]:
        """Convert Pydantic v2 ValidationError details into readable strings."""
        messages: list[str] = []
        for error in exc.errors():
            field = (
                ".".join(str(loc) for loc in error["loc"])
                if error["loc"]
                else "request"
            )
            messages.append(f"{field}: {error['msg']}")
        return messages
