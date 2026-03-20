"""Sample usage of the payment engine — shows log output.

By default SEND_REAL_REQUESTS=false, so no real HTTP call is made.
Set SEND_REAL_REQUESTS=true in .env (or the environment) to hit the real provider.
"""

import os

from dotenv import load_dotenv

load_dotenv()

SEND_REAL_REQUESTS = os.getenv("SEND_REAL_REQUESTS", "false").strip().lower() == "true"

from payment_engine import ChargeService, Config  # noqa: E402 (import after load_dotenv)

config = Config.from_env()
service = ChargeService(config)

params = {
    "merchant_id": "merchant_42",
    "order_id": "ord_abc123",
    "amount": 1500,
    "currency": "EUR",
    "card_token": "tok_visa_4242",
}

if SEND_REAL_REQUESTS:
    print("[mode] SEND_REAL_REQUESTS=true — making real HTTP request to provider\n")
    result = service.call(params)
else:
    import httpx
    import respx

    print("[mode] SEND_REAL_REQUESTS=false — using mock provider response\n")

    PROVIDER_URL = f"{config.provider_base_url}/charges"

    with respx.mock:
        respx.post(PROVIDER_URL).mock(
            return_value=httpx.Response(
                200,
                json={
                    "status": "approved",
                    "system_order_ref": "ord_98f7a6b5c4d3",
                    "amount": 1500,
                    "currency": "EUR",
                },
            )
        )
        result = service.call(params)

print("\n--- Result ---")
print(f"Status:       {result.status}")
print(f"Provider ref: {result.provider_ref}")
print(f"Amount:       {result.amount}")
