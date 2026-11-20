"""
Logging setup for MatchVision AI Computer Vision engine.
"""
import logging

def get_cv_logger(name: str = "cv_engine") -> logging.Logger:
    """Return a standard logger for CV components."""
    logger = logging.getLogger(f"matchvision.{name}")
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            fmt="%(asctime)s [%(levelname)s] [CV] %(name)s: %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    return logger
