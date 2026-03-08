"""
Logging System for TRACK
Provides centralized logging with file and console output.
"""

import logging
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional


def get_log_path() -> Path:
    """Get the path for log files."""
    if sys.platform == "win32":
        app_data = Path(os.environ.get("LOCALAPPDATA", Path.home()))
        log_dir = app_data / "TRACK" / "logs"
    else:
        log_dir = Path.home() / ".track" / "logs"
    
    log_dir.mkdir(parents=True, exist_ok=True)
    return log_dir


def setup_logging(
    level: int = logging.INFO,
    log_to_file: bool = True,
    log_to_console: bool = True
) -> logging.Logger:
    """
    Set up the application logging system.
    
    Args:
        level: Logging level (default: INFO)
        log_to_file: Whether to write logs to file
        log_to_console: Whether to write logs to console
    
    Returns:
        Configured root logger
    """
    root_logger = logging.getLogger()
    root_logger.setLevel(level)
    
    # Clear existing handlers
    root_logger.handlers.clear()
    
    # Create formatter
    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)-20s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    
    # Console handler
    if log_to_console:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(level)
        console_handler.setFormatter(formatter)
        root_logger.addHandler(console_handler)
    
    # File handler
    if log_to_file:
        log_dir = get_log_path()
        log_file = log_dir / f"track_{datetime.now().strftime('%Y%m%d')}.log"
        
        file_handler = logging.FileHandler(
            log_file,
            mode='a',
            encoding='utf-8'
        )
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)
    
    # Reduce noise from third-party libraries
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("PIL").setLevel(logging.WARNING)
    
    return root_logger


class PerformanceLogger:
    """Context manager for logging performance of code blocks."""
    
    def __init__(self, name: str, logger: Optional[logging.Logger] = None):
        self.name = name
        self.logger = logger or logging.getLogger(__name__)
        self.start_time: Optional[float] = None
    
    def __enter__(self):
        import time
        self.start_time = time.perf_counter()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        import time
        elapsed = (time.perf_counter() - self.start_time) * 1000
        self.logger.debug(f"{self.name} took {elapsed:.2f}ms")
        return False


class StateLogger:
    """Logger for tracking state transitions."""
    
    def __init__(self, name: str = "State"):
        self.logger = logging.getLogger(name)
        self.previous_state: Optional[str] = None
    
    def log_transition(self, new_state: str, reason: str = "") -> None:
        """Log a state transition."""
        if new_state != self.previous_state:
            msg = f"State: {self.previous_state} -> {new_state}"
            if reason:
                msg += f" ({reason})"
            self.logger.info(msg)
            self.previous_state = new_state
    
    def log_event(self, event: str) -> None:
        """Log an event within the current state."""
        self.logger.debug(f"Event in state {self.previous_state}: {event}")


# Convenience function
def get_logger(name: str) -> logging.Logger:
    """Get a logger with the given name."""
    return logging.getLogger(name)
