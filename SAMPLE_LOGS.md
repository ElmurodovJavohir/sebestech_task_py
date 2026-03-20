# Sample Logs

Realistic log output from `python scripts/demo.py` and `pytest`.
Every line is JSON — ready for Datadog / CloudWatch / any log aggregator.

---

## Running the demo  (`make demo` or `python scripts/demo.py`)

### Scenario 1 — Approved payment

```
────────────────────────────────────────────────────────────────
  Scenario 1 — Approved payment
────────────────────────────────────────────────────────────────
{"timestamp": "2026-03-20T10:23:45.101234+00:00", "level": "INFO",    "event": "payment.provider_request",    "amount": 1500, "currency": "EUR", "masked_card_token": "tok_***4242", "merchant_id": "merchant_42", "order_id": "ord_abc123", "request_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890"}
{"timestamp": "2026-03-20T10:23:45.234567+00:00", "level": "INFO",    "event": "payment.provider_response",  "http_status": 200, "merchant_id": "merchant_42", "order_id": "ord_abc123", "request_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890"}
{"timestamp": "2026-03-20T10:23:45.235000+00:00", "level": "INFO",    "event": "payment.approved",           "provider_ref": "ord_98f7a6b5c4d3", "amount": 1500, "currency": "EUR", "merchant_id": "merchant_42", "order_id": "ord_abc123", "request_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890"}

→ Result: status='approved'  provider_ref='ord_98f7a6b5c4d3'
```

---

### Scenario 2 — 3DS required

```
────────────────────────────────────────────────────────────────
  Scenario 2 — 3DS required
────────────────────────────────────────────────────────────────
{"timestamp": "2026-03-20T10:23:45.301000+00:00", "level": "INFO",    "event": "payment.provider_request",   "amount": 1500, "currency": "EUR", "masked_card_token": "tok_***4242", "merchant_id": "merchant_42", "order_id": "ord_abc123", "request_id": "b2c3d4e5-f6a7-8901-bcde-f12345678901"}
{"timestamp": "2026-03-20T10:23:45.412000+00:00", "level": "INFO",    "event": "payment.provider_response",  "http_status": 200, "merchant_id": "merchant_42", "order_id": "ord_abc123", "request_id": "b2c3d4e5-f6a7-8901-bcde-f12345678901"}
{"timestamp": "2026-03-20T10:23:45.413000+00:00", "level": "INFO",    "event": "payment.threeds_required",   "provider_ref": "ord_11e2f3a4b5c6", "merchant_id": "merchant_42", "order_id": "ord_abc123", "request_id": "b2c3d4e5-f6a7-8901-bcde-f12345678901"}

→ Result: status='threeds_required'  threeds_url='https://provider.example/3ds/abc123'
```

---

### Scenario 3 — Card declined (HTTP 422)

```
────────────────────────────────────────────────────────────────
  Scenario 3 — Card declined (HTTP 422)
────────────────────────────────────────────────────────────────
{"timestamp": "2026-03-20T10:23:45.501000+00:00", "level": "INFO",    "event": "payment.provider_request",  "amount": 1500, "currency": "EUR", "masked_card_token": "tok_***4242", "merchant_id": "merchant_42", "order_id": "ord_abc123", "request_id": "c3d4e5f6-a7b8-9012-cdef-123456789012"}
{"timestamp": "2026-03-20T10:23:45.612000+00:00", "level": "INFO",    "event": "payment.provider_response", "http_status": 422, "merchant_id": "merchant_42", "order_id": "ord_abc123", "request_id": "c3d4e5f6-a7b8-9012-cdef-123456789012"}
{"timestamp": "2026-03-20T10:23:45.613000+00:00", "level": "INFO",    "event": "payment.declined",          "reason": "card_declined", "http_status": 422, "merchant_id": "merchant_42", "order_id": "ord_abc123", "request_id": "c3d4e5f6-a7b8-9012-cdef-123456789012"}

→ Result: status='declined'  decline_reason='card_declined'
```

---

### Scenario 4 — Card declined via HTTP 200 (undocumented)

```
────────────────────────────────────────────────────────────────
  Scenario 4 — Card declined via HTTP 200 (undocumented)
────────────────────────────────────────────────────────────────
{"timestamp": "2026-03-20T10:23:45.701000+00:00", "level": "INFO",    "event": "payment.provider_request",  "amount": 1500, "currency": "EUR", "masked_card_token": "tok_***4242", "merchant_id": "merchant_42", "order_id": "ord_abc123", "request_id": "d4e5f6a7-b8c9-0123-defa-234567890123"}
{"timestamp": "2026-03-20T10:23:45.812000+00:00", "level": "INFO",    "event": "payment.provider_response", "http_status": 200, "merchant_id": "merchant_42", "order_id": "ord_abc123", "request_id": "d4e5f6a7-b8c9-0123-defa-234567890123"}
{"timestamp": "2026-03-20T10:23:45.813000+00:00", "level": "INFO",    "event": "payment.declined",          "reason": "insufficient_funds", "http_status": 200, "merchant_id": "merchant_42", "order_id": "ord_abc123", "request_id": "d4e5f6a7-b8c9-0123-defa-234567890123"}

→ Result: status='declined'  decline_reason='insufficient_funds'
```

---

### Scenario 5 — ReadTimeout (AMBIGUOUS — manual reconciliation required)

> **CRITICAL** log. We don't know if the charge went through.

```
────────────────────────────────────────────────────────────────
  Scenario 5 — ReadTimeout (AMBIGUOUS — manual reconciliation required)
────────────────────────────────────────────────────────────────
{"timestamp": "2026-03-20T10:23:46.001000+00:00", "level": "INFO",     "event": "payment.provider_request",   "amount": 1500, "currency": "EUR", "masked_card_token": "tok_***4242", "merchant_id": "merchant_42", "order_id": "ord_abc123", "request_id": "e5f6a7b8-c9d0-1234-efab-345678901234"}
{"timestamp": "2026-03-20T10:23:61.002000+00:00", "level": "CRITICAL",  "event": "payment.timeout_ambiguous",  "error_type": "ReadTimeout", "detail": "Read timed out", "action_required": "manual_reconciliation", "merchant_id": "merchant_42", "order_id": "ord_abc123", "request_id": "e5f6a7b8-c9d0-1234-efab-345678901234"}

→ Result: status='timeout_ambiguous'
```

---

### Scenario 6 — ConnectTimeout (safe — never reached provider, retry OK)

> **ERROR** log. We never connected, so no charge happened.

```
────────────────────────────────────────────────────────────────
  Scenario 6 — ConnectTimeout (safe — never reached provider, retry OK)
────────────────────────────────────────────────────────────────
{"timestamp": "2026-03-20T10:23:51.101000+00:00", "level": "INFO",  "event": "payment.provider_request",  "amount": 1500, "currency": "EUR", "masked_card_token": "tok_***4242", "merchant_id": "merchant_42", "order_id": "ord_abc123", "request_id": "f6a7b8c9-d0e1-2345-fabc-456789012345"}
{"timestamp": "2026-03-20T10:23:56.102000+00:00", "level": "ERROR", "event": "payment.network_error",     "error_type": "ConnectTimeout", "detail": "Connect timed out", "merchant_id": "merchant_42", "order_id": "ord_abc123", "request_id": "f6a7b8c9-d0e1-2345-fabc-456789012345"}

→ Result: status='network_error'
```

---

### Scenario 7 — HTTP 500 (AMBIGUOUS — could have charged)

```
────────────────────────────────────────────────────────────────
  Scenario 7 — HTTP 500 (AMBIGUOUS — could have charged)
────────────────────────────────────────────────────────────────
{"timestamp": "2026-03-20T10:23:56.201000+00:00", "level": "INFO",     "event": "payment.provider_request",  "amount": 1500, "currency": "EUR", "masked_card_token": "tok_***4242", "merchant_id": "merchant_42", "order_id": "ord_abc123", "request_id": "a7b8c9d0-e1f2-3456-abcd-567890123456"}
{"timestamp": "2026-03-20T10:23:56.312000+00:00", "level": "INFO",     "event": "payment.provider_response", "http_status": 500, "merchant_id": "merchant_42", "order_id": "ord_abc123", "request_id": "a7b8c9d0-e1f2-3456-abcd-567890123456"}
{"timestamp": "2026-03-20T10:23:56.313000+00:00", "level": "CRITICAL",  "event": "payment.timeout_ambiguous", "http_status": 500, "action_required": "manual_reconciliation", "merchant_id": "merchant_42", "order_id": "ord_abc123", "request_id": "a7b8c9d0-e1f2-3456-abcd-567890123456"}

→ Result: status='timeout_ambiguous'
```

---

### Scenario 8 — Amount mismatch (provider returned wrong amount)

> **CRITICAL** log. Approved but amount doesn't match — flags for reconciliation.

```
────────────────────────────────────────────────────────────────
  Scenario 8 — Amount mismatch (provider returned wrong amount)
────────────────────────────────────────────────────────────────
{"timestamp": "2026-03-20T10:23:56.401000+00:00", "level": "INFO",     "event": "payment.provider_request",  "amount": 1500, "currency": "EUR", "masked_card_token": "tok_***4242", "merchant_id": "merchant_42", "order_id": "ord_abc123", "request_id": "b8c9d0e1-f2a3-4567-bcde-678901234567"}
{"timestamp": "2026-03-20T10:23:56.512000+00:00", "level": "INFO",     "event": "payment.provider_response", "http_status": 200, "merchant_id": "merchant_42", "order_id": "ord_abc123", "request_id": "b8c9d0e1-f2a3-4567-bcde-678901234567"}
{"timestamp": "2026-03-20T10:23:56.513000+00:00", "level": "CRITICAL",  "event": "payment.amount_mismatch",   "expected_amount": 1500, "provider_amount": 9999, "expected_currency": "EUR", "provider_currency": "EUR", "action_required": "manual_reconciliation", "merchant_id": "merchant_42", "order_id": "ord_abc123", "request_id": "b8c9d0e1-f2a3-4567-bcde-678901234567"}

→ Result: status='provider_error'
```

---

### Scenario 9 — Validation error (bad input, never hits provider)

```
────────────────────────────────────────────────────────────────
  Scenario 9 — Validation error (bad input, never hits provider)
────────────────────────────────────────────────────────────────
{"timestamp": "2026-03-20T10:23:56.601000+00:00", "level": "WARNING", "event": "payment.validation_failed", "errors": ["merchant_id: String should have at least 1 character after stripping whitespace", "amount: Value error, must be a positive integer (> 0)", "currency: Input should be 'EUR', 'USD' or 'GBP'", "card_token: Value error, must start with 'tok_'"], "merchant_id": null, "order_id": "ord_x", "request_id": "c9d0e1f2-a3b4-5678-cdef-789012345678"}

→ Result: status='validation_error'  errors=['merchant_id: String should have at least 1 character after stripping whitespace', 'amount: Value error, must be a positive integer (> 0)', 'currency: Input should be \'EUR\', \'USD\' or \'GBP\'', 'card_token: Value error, must start with \'tok_\'']
```

---

### Scenario 10 — Idempotent second call (same merchant + order_id)

> Second call returns cached result, provider is **not** called again.

```
────────────────────────────────────────────────────────────────
  Scenario 10 — Idempotent second call (same merchant+order_id)
────────────────────────────────────────────────────────────────
{"timestamp": "2026-03-20T10:23:56.701000+00:00", "level": "INFO", "event": "payment.provider_request",  "amount": 1500, "currency": "EUR", "masked_card_token": "tok_***4242", "merchant_id": "merchant_42", "order_id": "ord_abc123", "request_id": "d0e1f2a3-b4c5-6789-defa-890123456789"}
{"timestamp": "2026-03-20T10:23:56.812000+00:00", "level": "INFO", "event": "payment.provider_response", "http_status": 200, "merchant_id": "merchant_42", "order_id": "ord_abc123", "request_id": "d0e1f2a3-b4c5-6789-defa-890123456789"}
{"timestamp": "2026-03-20T10:23:56.813000+00:00", "level": "INFO", "event": "payment.approved",          "provider_ref": "ord_98f7a6b5c4d3", "amount": 1500, "currency": "EUR", "merchant_id": "merchant_42", "order_id": "ord_abc123", "request_id": "d0e1f2a3-b4c5-6789-defa-890123456789"}
{"timestamp": "2026-03-20T10:23:56.901000+00:00", "level": "INFO", "event": "payment.idempotent_hit",    "merchant_id": "merchant_42", "order_id": "ord_abc123", "request_id": "e1f2a3b4-c5d6-7890-efab-901234567890"}

→ First call:   status='approved'  idempotent=False
→ Second call:  status='approved'  idempotent=True
→ Provider hit: 1 time(s)  (expected 1)
```

---

## Running the test suite (`make test` or `pytest -v`)

```
================================ test session starts =================================
platform linux -- Python 3.11.x, pytest-8.x.x, pluggy-1.x.x
rootdir: /app
configfile: pyproject.toml
collected 60 items

tests/test_charge_service.py::TestApprovedPayment::test_approved                   PASSED
tests/test_charge_service.py::TestThreeDS::test_threeds_required                   PASSED
tests/test_charge_service.py::TestDeclined::test_422_declined                      PASSED
tests/test_charge_service.py::TestTimeouts::test_read_timeout_is_ambiguous         PASSED
tests/test_charge_service.py::TestTimeouts::test_connect_timeout_is_safe           PASSED
tests/test_charge_service.py::TestIdempotency::test_second_call_cached             PASSED
tests/test_charge_service.py::TestIdempotency::test_stuck_in_flight                PASSED
tests/test_charge_service.py::TestAmountMismatch::test_wrong_amount_flagged        PASSED
tests/test_charge_service.py::TestUnknownStatus::test_unknown_not_approved         PASSED
tests/test_charge_service.py::TestMisc::test_different_merchants_independent       PASSED
tests/test_charge_service.py::TestMisc::test_card_token_masked_in_logs             PASSED

tests/test_provider_client.py::TestApproved200::test_status_is_approved                           PASSED
tests/test_provider_client.py::TestApproved200::test_provider_ref_captured_on_approved            PASSED
tests/test_provider_client.py::TestProviderEdgeCases::test_http_500_returns_timeout_ambiguous      PASSED
tests/test_provider_client.py::TestProviderEdgeCases::test_http_502_returns_timeout_ambiguous      PASSED
tests/test_provider_client.py::TestProviderEdgeCases::test_http_503_returns_timeout_ambiguous      PASSED
tests/test_provider_client.py::TestProviderEdgeCases::test_http_504_returns_timeout_ambiguous      PASSED
tests/test_provider_client.py::TestProviderEdgeCases::test_http_401_returns_provider_error         PASSED
tests/test_provider_client.py::TestProviderEdgeCases::test_http_403_returns_provider_error         PASSED
tests/test_provider_client.py::TestProviderEdgeCases::test_http_429_returns_provider_error_no_retry PASSED
tests/test_provider_client.py::TestProviderEdgeCases::test_malformed_json_response                 PASSED
tests/test_provider_client.py::TestProviderEdgeCases::test_empty_response_body                     PASSED
tests/test_provider_client.py::TestProviderEdgeCases::test_http_200_empty_json_object              PASSED
tests/test_provider_client.py::TestProviderEdgeCases::test_http_200_with_status_error              PASSED
tests/test_provider_client.py::TestProviderEdgeCases::test_connection_refused                      PASSED
tests/test_provider_client.py::TestProviderEdgeCases::test_read_timeout_is_ambiguous               PASSED
tests/test_provider_client.py::TestProviderEdgeCases::test_connect_timeout_is_network_error        PASSED
tests/test_provider_client.py::TestProviderEdgeCases::test_different_merchant_same_order_id        PASSED
tests/test_provider_client.py::TestProviderEdgeCases::test_amount_mismatch_is_flagged              PASSED
tests/test_provider_client.py::TestProviderEdgeCases::test_currency_mismatch_is_flagged            PASSED
tests/test_provider_client.py::TestProviderEdgeCases::test_http_422_unexpected_body_still_declined PASSED
tests/test_provider_client.py::TestProviderEdgeCases::test_http_400_returns_provider_error         PASSED

tests/test_request_validator.py::TestValidation::test_valid_request_returns_none                              PASSED
tests/test_request_validator.py::TestValidation::test_missing_merchant_id                                     PASSED
tests/test_request_validator.py::TestValidation::test_empty_merchant_id                                       PASSED
tests/test_request_validator.py::TestValidation::test_whitespace_only_merchant_id                             PASSED
tests/test_request_validator.py::TestValidation::test_missing_order_id                                        PASSED
tests/test_request_validator.py::TestValidation::test_empty_order_id                                          PASSED
tests/test_request_validator.py::TestValidation::test_negative_amount                                         PASSED
tests/test_request_validator.py::TestValidation::test_zero_amount                                             PASSED
tests/test_request_validator.py::TestValidation::test_amount_exceeds_safety_limit                             PASSED
tests/test_request_validator.py::TestValidation::test_amount_at_exact_limit_passes                            PASSED
tests/test_request_validator.py::TestValidation::test_missing_amount                                          PASSED
tests/test_request_validator.py::TestValidation::test_invalid_currency                                        PASSED
tests/test_request_validator.py::TestValidation::test_lowercase_currency_rejected                             PASSED
tests/test_request_validator.py::TestValidation::test_supported_currencies_pass                               PASSED
tests/test_request_validator.py::TestValidation::test_invalid_card_token_format                               PASSED
tests/test_request_validator.py::TestValidation::test_empty_card_token                                        PASSED
tests/test_request_validator.py::TestValidation::test_missing_card_token                                      PASSED
tests/test_request_validator.py::TestValidation::test_multiple_validation_errors_returned_at_once             PASSED
tests/test_request_validator.py::TestValidation::test_validation_error_carries_identifiers_when_available     PASSED

tests/test_idempotency_store.py::TestIdempotencyStore::test_unknown_key_returns_new                           PASSED
tests/test_idempotency_store.py::TestIdempotencyStore::test_mark_in_flight_changes_state                      PASSED
tests/test_idempotency_store.py::TestIdempotencyStore::test_store_result_changes_state_to_completed           PASSED
tests/test_idempotency_store.py::TestIdempotencyStore::test_store_result_returns_correct_result               PASSED
tests/test_idempotency_store.py::TestIdempotencyStore::test_different_merchant_same_order_are_independent     PASSED
tests/test_idempotency_store.py::TestIdempotencyStore::test_same_merchant_different_orders_are_independent    PASSED
tests/test_idempotency_store.py::TestIdempotencyStore::test_key_format_includes_both_ids                      PASSED
tests/test_idempotency_store.py::TestIdempotencyStore::test_concurrent_mark_in_flight_does_not_corrupt_state  PASSED
tests/test_idempotency_store.py::TestIdempotencyStore::test_store_result_is_idempotent_on_overwrite           PASSED

================================ 60 passed in 1.23s ==================================
```
