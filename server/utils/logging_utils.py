import logging
import os
from datetime import datetime

try:
    from colorama import Fore, Style, init
    init(autoreset=True)
    COLOR_ENABLED = True
except ImportError:
    COLOR_ENABLED = False


class CustomFormatter(logging.Formatter):
    """Add color and timestamp formatting."""
    COLORS = {
        logging.DEBUG: Fore.CYAN if COLOR_ENABLED else "",
        logging.INFO: Fore.GREEN if COLOR_ENABLED else "",
        logging.WARNING: Fore.YELLOW if COLOR_ENABLED else "",
        logging.ERROR: Fore.RED if COLOR_ENABLED else "",
        logging.CRITICAL: Fore.MAGENTA if COLOR_ENABLED else "",
    }

    def format(self, record):
        color = self.COLORS.get(record.levelno, "")
        reset = Style.RESET_ALL if COLOR_ENABLED else ""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        prefix = f"[{timestamp}] [{record.levelname}] ({record.name}): "
        return f"{color}{prefix}{record.getMessage()}{reset}"


# ---------- CENTRAL LOGGER CONFIGURATION ----------

def setup_global_logger(level=logging.INFO, log_to_file=False):
    """
    Configure a single root logger for the entire app.
    Every module logger will inherit from it.
    """
    root_logger = logging.getLogger()
    root_logger.setLevel(level)

    # Avoid duplicate handlers if called multiple times
    if root_logger.handlers:
        return root_logger

    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(CustomFormatter())
    root_logger.addHandler(console_handler)

    # Optional file logging
    if log_to_file:
        os.makedirs("logs", exist_ok=True)
        file_handler = logging.FileHandler("logs/app.log", mode="a", encoding="utf-8")
        file_handler.setFormatter(logging.Formatter(
            "%(asctime)s [%(levelname)s] (%(name)s): %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        ))
        root_logger.addHandler(file_handler)
    for name in ["uvicorn", "uvicorn.error", "uvicorn.access", "fastapi"]:
        logger = logging.getLogger(name)
        logger.handlers = root_logger.handlers  # share handlers
        logger.setLevel(level)
        logger.propagate = False

    return root_logger
    return root_logger


def get_logger(name: str):
    """
    Returns a child logger using the centralized root config.
    Example: get_logger("graph_cache")
    """
    return logging.getLogger(name)
