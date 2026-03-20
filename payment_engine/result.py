from dataclasses import dataclass, field
from enum import StrEnum

__all__ = ["PaymentStatus", "Result"]


class PaymentStatus(StrEnum):
    APPROVED = "approved"
    THREEDS_REQUIRED = "threeds_required"
    DECLINED = "declined"
    VALIDATION_ERROR = "validation_error"
    TIMEOUT_AMBIGUOUS = "timeout_ambiguous"
    NETWORK_ERROR = "network_error"
    PROVIDER_ERROR = "provider_error"
    DUPLICATE_IN_FLIGHT = "duplicate_in_flight"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class Result:
    status: PaymentStatus
    merchant_id: str | None = None
    order_id: str | None = None
    amount: int | None = None
    currency: str | None = None
    provider_ref: str | None = None
    threeds_url: str | None = None
    decline_reason: str | None = None
    errors: list[str] = field(default_factory=list)
    idempotent: bool = False
    raw_provider_response: dict | None = None


__all__ = ["PaymentStatus", "Result"]
