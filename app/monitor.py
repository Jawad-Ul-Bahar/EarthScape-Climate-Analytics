import logging
import os
import time
from datetime import datetime, timezone
from flask import g, request
from config import Config
from app.db import col

_logger = None


def get_logger():
    global _logger
    if _logger is not None:
        return _logger

    os.makedirs(Config.LOG_DIR, exist_ok=True)
    log_path = os.path.join(Config.LOG_DIR, "app.log")

    logger = logging.getLogger("earthscape")
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        handler = logging.FileHandler(log_path, encoding="utf-8")
        formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    _logger = logger
    return logger


def register_monitoring(app):
    logger = get_logger()

    @app.before_request
    def _start_timer():
        g._req_start = time.perf_counter()

    @app.after_request
    def _record_perf(response):
        if request.path.startswith("/static/"):
            return response
        start = getattr(g, "_req_start", None)
        if start is None:
            return response
        duration_ms = round((time.perf_counter() - start) * 1000.0, 2)
        try:
            col("perf_log").insert_one({
                "method": request.method,
                "path": request.path,
                "status": response.status_code,
                "duration_ms": duration_ms,
                "timestamp": datetime.now(timezone.utc),
            })
        except Exception as exc:
            logger.warning("perf_log write failed: %s", type(exc).__name__)
        return response
