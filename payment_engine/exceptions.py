# NOTE: This module is intentionally not used.
# The service design returns Result objects instead of raising exceptions,
# so there is no use for custom exception classes.
# Kept as a placeholder — in a future design where callers prefer try/except
# over checking result.status, these could be raised instead.
