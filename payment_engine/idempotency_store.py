# in-memory store, would use redis in prod
import threading
from .result import Result

_SENTINEL_IN_FLIGHT = "in_flight"


class IdempotencyStore:
    """Tracks (merchant_id, order_id) to prevent double charges."""

    def __init__(self):
        self._store = {}
        self._lock = threading.Lock()

    def _key(self, merchant_id, order_id):
        # Use a tuple instead of string concatenation to avoid key collisions.
        # e.g. merchant="a:b", order="c"  would collide with  merchant="a", order="b:c"
        # if we used f"{merchant_id}:{order_id}".
        return (merchant_id, order_id)

    def check(self, merchant_id, order_id):
        """Returns (state, cached_result). State is 'new', 'in_flight', or 'completed'."""
        key = self._key(merchant_id, order_id)
        with self._lock:
            entry = self._store.get(key)

        if entry is None:
            return "new", None
        if entry == _SENTINEL_IN_FLIGHT:
            return "in_flight", None
        return "completed", entry

    def mark_in_flight(self, merchant_id, order_id):
        key = self._key(merchant_id, order_id)
        with self._lock:
            self._store[key] = _SENTINEL_IN_FLIGHT

    def store_result(self, merchant_id, order_id, result):
        key = self._key(merchant_id, order_id)
        with self._lock:
            self._store[key] = result
