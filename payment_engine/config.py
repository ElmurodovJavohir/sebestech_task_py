import os
from dataclasses import dataclass, field

__all__ = ["Config"]


@dataclass
class Config:
    provider_base_url: str = "https://api.paymentprovider.com"
    bearer_token: str = "test_token_xxx"
    connect_timeout: float = 5.0
    read_timeout: float = 15.0
    max_amount: int = 10_000_00  # safety limit — 1,000,000 cents = €10,000
    supported_currencies: tuple = field(default_factory=lambda: ("EUR", "USD", "GBP"))

    @classmethod
    def from_env(cls) -> "Config":
        """Load config from environment variables.

        Reads a .env file automatically if python-dotenv is available.
        All variables are optional — falls back to safe defaults.
        """
        return cls(
            provider_base_url=os.getenv(
                "PROVIDER_BASE_URL", "https://api.paymentprovider.com"
            ),
            bearer_token=os.getenv("BEARER_TOKEN", "test_token_xxx"),
            connect_timeout=float(os.getenv("CONNECT_TIMEOUT", "5.0")),
            read_timeout=float(os.getenv("READ_TIMEOUT", "15.0")),
            max_amount=int(os.getenv("MAX_AMOUNT", "1000000")),
        )
