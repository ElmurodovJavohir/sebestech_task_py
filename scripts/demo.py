#!/usr/bin/env python3
"""
Demo script — shows every payment scenario with realistic log output.

Run directly:
    python scripts/demo.py

Or via Docker:
    make demo

No real HTTP calls are made; the provider is stubbed with respx.
"""

import httpx
import respx

from payment_engine import ChargeService, Config
from payment_engine.idempotency_store import IdempotencyStore

PROVIDER_URL = "https://api.paymentprovider.com/charges"

config = Config(
    provider_base_url="https://api.paymentprovider.com",
    bearer_token="demo_token_xyz",
)

BASE_PARAMS = {
    "merchant_id": "merchant_42",
    "order_id": "ord_abc123",
    "amount": 1500,
    "currency": "EUR",
    "card_token": "tok_visa_4242",
}


def _fresh_service():
    """Return a ChargeService with a clean idempotency store."""
    return ChargeService(config=config, idempotency_store=IdempotencyStore())


def banner(title: str):
    print(f"\n{'─' * 64}")
    print(f"  {title}")
    print(f"{'─' * 64}")


# ── Scenario 1: Approved ──────────────────────────────────────────────────────
banner("Scenario 1 — Approved payment")
service = _fresh_service()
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
    result = service.call(BASE_PARAMS)
print(f"\n→ Result: status={result.status!r}  provider_ref={result.provider_ref!r}")

# ── Scenario 2: 3DS required ──────────────────────────────────────────────────
banner("Scenario 2 — 3DS required")
service = _fresh_service()
with respx.mock:
    respx.post(PROVIDER_URL).mock(
        return_value=httpx.Response(
            200,
            json={
                "status": "threeds_required",
                "system_order_ref": "ord_11e2f3a4b5c6",
                "amount": 1500,
                "currency": "EUR",
                "threeds_url": "https://provider.example/3ds/abc123",
            },
        )
    )
    result = service.call(BASE_PARAMS)
print(f"\n→ Result: status={result.status!r}  threeds_url={result.threeds_url!r}")

# ── Scenario 3: Card declined (HTTP 422) ─────────────────────────────────────
banner("Scenario 3 — Card declined (HTTP 422)")
service = _fresh_service()
with respx.mock:
    respx.post(PROVIDER_URL).mock(
        return_value=httpx.Response(
            422,
            json={"status": "error", "reason": "card_declined"},
        )
    )
    result = service.call(BASE_PARAMS)
print(f"\n→ Result: status={result.status!r}  decline_reason={result.decline_reason!r}")

# ── Scenario 4: Card declined via HTTP 200 (undocumented) ────────────────────
banner("Scenario 4 — Card declined via HTTP 200 (undocumented)")
service = _fresh_service()
with respx.mock:
    respx.post(PROVIDER_URL).mock(
        return_value=httpx.Response(
            200,
            json={"status": "error", "reason": "insufficient_funds"},
        )
    )
    result = service.call(BASE_PARAMS)
print(f"\n→ Result: status={result.status!r}  decline_reason={result.decline_reason!r}")

# ── Scenario 5: Read timeout (AMBIGUOUS — money state unknown) ────────────────
banner("Scenario 5 — ReadTimeout (AMBIGUOUS — manual reconciliation required)")
service = _fresh_service()
with respx.mock:
    respx.post(PROVIDER_URL).mock(side_effect=httpx.ReadTimeout("Read timed out"))
    result = service.call(BASE_PARAMS)
print(f"\n→ Result: status={result.status!r}")

# ── Scenario 6: Connect timeout (safe — never reached provider) ───────────────
banner("Scenario 6 — ConnectTimeout (safe — never reached provider, retry OK)")
service = _fresh_service()
with respx.mock:
    respx.post(PROVIDER_URL).mock(side_effect=httpx.ConnectTimeout("Connect timed out"))
    result = service.call(BASE_PARAMS)
print(f"\n→ Result: status={result.status!r}")

# ── Scenario 7: Provider 500 (AMBIGUOUS) ─────────────────────────────────────
banner("Scenario 7 — HTTP 500 (AMBIGUOUS — could have charged)")
service = _fresh_service()
with respx.mock:
    respx.post(PROVIDER_URL).mock(
        return_value=httpx.Response(500, text="Internal Server Error")
    )
    result = service.call(BASE_PARAMS)
print(f"\n→ Result: status={result.status!r}")

# ── Scenario 8: Amount mismatch ───────────────────────────────────────────────
banner("Scenario 8 — Amount mismatch (provider returned wrong amount)")
service = _fresh_service()
with respx.mock:
    respx.post(PROVIDER_URL).mock(
        return_value=httpx.Response(
            200,
            json={
                "status": "approved",
                "system_order_ref": "ord_bad_amount",
                "amount": 9999,   # we sent 1500
                "currency": "EUR",
            },
        )
    )
    result = service.call(BASE_PARAMS)
print(f"\n→ Result: status={result.status!r}")

# ── Scenario 9: Validation error ─────────────────────────────────────────────
banner("Scenario 9 — Validation error (bad input, never hits provider)")
service = _fresh_service()
result = service.call(
    {
        "merchant_id": "",        # empty
        "order_id": "ord_x",
        "amount": -100,           # negative
        "currency": "XYZ",        # unsupported
        "card_token": "card_no_prefix",  # wrong prefix
    }
)
print(f"\n→ Result: status={result.status!r}  errors={result.errors}")

# ── Scenario 10: Idempotent second call ───────────────────────────────────────
banner("Scenario 10 — Idempotent second call (same merchant+order_id)")
service = _fresh_service()
with respx.mock:
    route = respx.post(PROVIDER_URL).mock(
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
    r1 = service.call(BASE_PARAMS)
    r2 = service.call(BASE_PARAMS)  # same params — should NOT hit provider again

print(f"\n→ First call:   status={r1.status!r}  idempotent={r1.idempotent}")
print(f"→ Second call:  status={r2.status!r}  idempotent={r2.idempotent}")
print(f"→ Provider hit: {route.call_count} time(s)  (expected 1)")

print(f"\n{'─' * 64}")
print("  All scenarios complete.")
print(f"{'─' * 64}\n")
