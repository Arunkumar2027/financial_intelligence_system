"""Structured logging via structlog."""
import logging, sys
try:
    import structlog
    def get_logger(name: str):
        return structlog.get_logger(name)
except ImportError:
    def get_logger(name: str):
        return logging.getLogger(name)
