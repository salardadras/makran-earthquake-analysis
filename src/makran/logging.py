"""Configure consistent, opt-in command-line logging for research runs."""

from __future__ import annotations

import logging

LOGGER_NAME = "makran"


def get_logger(name: str) -> logging.Logger:
    """Return a project logger without configuring application handlers."""
    return logging.getLogger(f"{LOGGER_NAME}.{name}")


def configure_logging() -> None:
    """Configure the CLI's stderr logger once without exposing input records."""
    logger = logging.getLogger(LOGGER_NAME)
    if not any(getattr(handler, "_makran_cli", False) for handler in logger.handlers):
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(levelname)s: %(message)s"))
        handler._makran_cli = True
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
