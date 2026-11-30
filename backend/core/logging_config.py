import logging
from logging.handlers import RotatingFileHandler

from backend.core.config import LOG_LEVEL, ensure_data_directory, get_logs_dir


def configure_logging() -> logging.Logger:
    """Configure application logging without recording sensitive student PII."""
    ensure_data_directory()

    logger = logging.getLogger("edupredict")
    if logger.handlers:
        return logger

    level = getattr(logging, LOG_LEVEL, logging.INFO)
    logger.setLevel(level)

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
    )

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)

    try:
        file_handler = RotatingFileHandler(
            get_logs_dir() / "edupredict.log",
            maxBytes=2 * 1024 * 1024,
            backupCount=3,
            encoding="utf-8",
        )
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    except OSError:
        pass

    logger.propagate = False
    return logger


def shutdown_logging() -> None:
    """Close and detach handlers cleanly on app shutdown."""
    logger = logging.getLogger("edupredict")
    for handler in list(logger.handlers):
        try:
            handler.flush()
            handler.close()
        except Exception:
            pass
        logger.removeHandler(handler)
