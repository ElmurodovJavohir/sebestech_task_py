"""Tests for IdempotencyStore.

Verifies state transitions, thread-safety basics, and key isolation between
different (merchant_id, order_id) combinations.
"""

import threading

import pytest

from payment_engine.idempotency_store import IdempotencyStore
from payment_engine.result import PaymentStatus, Result


@pytest.fixture
def store() -> IdempotencyStore:
    return IdempotencyStore()


@pytest.fixture
def approved_result() -> Result:
    return Result(
        status=PaymentStatus.APPROVED,
        merchant_id="merchant_42",
        order_id="ord_abc",
        amount=1500,
        currency="EUR",
        provider_ref="ord_prov_ref",
    )


class TestIdempotencyStore:
    """State machine tests for the in-memory idempotency store."""

    # ---- Initial state ----

    def test_unknown_key_returns_new(self, store):
        state, result = store.check("merchant_1", "ord_1")
        assert state == "new"
        assert result is None

    # ---- in_flight transition ----

    def test_mark_in_flight_changes_state(self, store):
        store.mark_in_flight("merchant_1", "ord_1")
        state, result = store.check("merchant_1", "ord_1")
        assert state == "in_flight"
        assert result is None

    # ---- completed transition ----

    def test_store_result_changes_state_to_completed(self, store, approved_result):
        store.mark_in_flight("merchant_42", "ord_abc")
        store.store_result("merchant_42", "ord_abc", approved_result)
        state, cached = store.check("merchant_42", "ord_abc")
        assert state == "completed"
        assert cached is not None

    def test_store_result_returns_correct_result(self, store, approved_result):
        store.mark_in_flight("merchant_42", "ord_abc")
        store.store_result("merchant_42", "ord_abc", approved_result)
        _, cached = store.check("merchant_42", "ord_abc")
        assert cached.status == PaymentStatus.APPROVED
        assert cached.provider_ref == "ord_prov_ref"

    # ---- Key isolation ----

    def test_different_merchant_same_order_are_independent(self, store, approved_result):
        store.mark_in_flight("merchant_A", "ord_1")
        state_b, _ = store.check("merchant_B", "ord_1")
        assert state_b == "new"

    def test_same_merchant_different_orders_are_independent(self, store, approved_result):
        store.mark_in_flight("merchant_42", "ord_1")
        state_2, _ = store.check("merchant_42", "ord_2")
        assert state_2 == "new"

    def test_key_format_includes_both_ids(self, store):
        """Verify key composition doesn't collide on 'a:bc' vs 'ab:c'."""
        store.mark_in_flight("a", "bc")
        state, _ = store.check("ab", "c")
        assert state == "new"

    # ---- Thread safety ----

    def test_concurrent_mark_in_flight_does_not_corrupt_state(self, store):
        """Multiple threads marking in_flight should not cause exceptions or data loss."""
        errors = []

        def mark(merchant_id, order_id):
            try:
                store.mark_in_flight(merchant_id, order_id)
            except Exception as e:
                errors.append(e)

        threads = [
            threading.Thread(target=mark, args=(f"merchant_{i}", f"ord_{i}"))
            for i in range(50)
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert not errors
        # All 50 entries should be in_flight.
        for i in range(50):
            state, _ = store.check(f"merchant_{i}", f"ord_{i}")
            assert state == "in_flight"

    def test_store_result_is_idempotent_on_overwrite(self, store, approved_result):
        """Storing a result twice for the same key does not raise."""
        store.mark_in_flight("merchant_42", "ord_abc")
        store.store_result("merchant_42", "ord_abc", approved_result)
        store.store_result("merchant_42", "ord_abc", approved_result)  # should not raise
        state, cached = store.check("merchant_42", "ord_abc")
        assert state == "completed"
