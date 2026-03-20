import json
import logging
import datetime

# attrs we dont want in the json output
_STANDARD_LOG_ATTRS = frozenset(
    {
        "name",
        "msg",
        "args",
        "levelname",
        "levelno",
        "pathname",
        "filename",
        "module",
        "exc_info",
        "exc_text",
        "stack_info",
        "lineno",
        "funcName",
        "created",
        "msecs",
        "relativeCreated",
        "thread",
        "threadName",
        "processName",
        "process",
        "message",
        "taskName",
    }
)


def mask_card_token(token):
    """Mask card token for logging - never log full token."""
    if not token or len(token) <= 4:
        return "tok_***"
    return f"tok_***{token[-4:]}"


class _JsonFormatter(logging.Formatter):
    def format(self, record):
        log_data = {
            "timestamp": datetime.datetime.now(datetime.UTC).isoformat(),
            "level": record.levelname,
            "event": record.getMessage(),
        }
        for k, v in record.__dict__.items():
            if k not in _STANDARD_LOG_ATTRS and not k.startswith("_"):
                log_data[k] = v
        return json.dumps(log_data, default=str)


class PaymentLogger:
    def __init__(self):
        logger = logging.getLogger("payment_engine")
        if not logger.handlers:
            handler = logging.StreamHandler()
            handler.setFormatter(_JsonFormatter())
            logger.addHandler(handler)
            logger.setLevel(logging.DEBUG)
        self._logger = logger

    def info(self, event, **context):
        self._emit(logging.INFO, event, **context)

    def warning(self, event, **context):
        self._emit(logging.WARNING, event, **context)

    def error(self, event, **context):
        self._emit(logging.ERROR, event, **context)

    def critical(self, event, **context):
        self._emit(logging.CRITICAL, event, **context)

    def _emit(self, level, event, **context):
        self._logger.log(level, event, extra=context)
