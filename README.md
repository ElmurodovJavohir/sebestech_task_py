# Payment Engine

Charge service with idempotency. One entry point: `ChargeService.call(params)`.

## Setup

**1. Configure environment**

```bash
cp .env.example .env
# edit .env and set your BEARER_TOKEN
```

Key variables in `.env`:

| Variable | Default | Description |
|---|---|---|
| `BEARER_TOKEN` | _(required for real calls)_ | Provider API token |
| `PROVIDER_BASE_URL` | `https://api.paymentprovider.com` | Provider base URL |
| `SEND_REAL_REQUESTS` | `false` | `false` = mock provider, `true` = real HTTP |
| `CONNECT_TIMEOUT` | `5.0` | Seconds before giving up on connect |
| `READ_TIMEOUT` | `15.0` | Seconds before giving up on read |
| `MAX_AMOUNT` | `1000000` | Safety cap in cents (€10,000) |

**2. Run**

With Docker (no local Python needed):

```bash
make test    # run the full test suite
make demo    # run all 10 scenarios with mock provider, print logs
```

Locally (requires Python 3.11+):

```bash
make dev             # install + run tests
python sample_usage.py   # try a single charge (mock by default)
```

To try a real provider call, set `SEND_REAL_REQUESTS=true` in `.env` and add your `BEARER_TOKEN`.

**See logs without running anything:** [`SAMPLE_LOGS.md`](./SAMPLE_LOGS.md) contains
the full JSON log output for every scenario and the complete `pytest -v` result.

## Usage

```python
from payment_engine import ChargeService, Config

service = ChargeService(Config(bearer_token="your_token"))
result = service.call({
    "merchant_id": "merchant_42",
    "order_id": "ord_abc123",
    "amount": 1500,
    "currency": "EUR",
    "card_token": "tok_visa_4242",
})

if result.status == "approved":
    print(f"Done: {result.provider_ref}")
elif result.status == "timeout_ambiguous":
    print("Need manual check - dont know if charge went through")
```

## Design notes

- **timeout_ambiguous**: When we get a ReadTimeout or 5xx, we dont know if the charge happened. Cant retry automatically, needs manual reconciliation.
- **Idempotency**: Same (merchant_id, order_id) wont hit the provider twice. Returns cached result.
- **Amount check**: We verify the provider returns the same amount/currency we sent.

## Statuses

- `approved` - charge went through
- `threeds_required` - need 3DS redirect
- `declined` - card rejected
- `timeout_ambiguous` - dont know, need manual check
- `network_error` - never reached provider, safe to retry
- `provider_error` - something wrong on their end
- `validation_error` - bad input

## Production TODO

- Use Redis for idempotency store instead of in-memory
- Add reconciliation job for ambiguous transactions
- Circuit breaker for provider outages
- Webhook handling for 3DS

## Skipped

- **No HTTP framework** — not required by the task; pure service layer only
- **No real DB** — in-memory store is sufficient to demonstrate the concept
- **No retry logic** — intentionally skipped: retrying without a distributed
  idempotency store risks double charges; the ambiguous-timeout path flags this
  for manual reconciliation instead
- **No async** — out of scope for a synchronous service layer demo
- **No webhook handling for 3DS** — returning the `threeds_url` is the right
  boundary for this service; the actual redirect flow belongs in the HTTP layer
