"""
Configuration Management System for TRACK
Handles settings persistence, loading, and default values.
"""

import json
import os
import sys
from pathlib import Path
from dataclasses import dataclass, field, asdict
from typing import Optional
import logging

logger = logging.getLogger(__name__)


def get_settings_path() -> Path:
    """
    Get the correct settings file path for both Python and packaged .exe mode.
    Uses AppData on Windows for user-specific settings persistence.
    """
    if sys.platform == "win32":
        # Use AppData/Local for Windows
        app_data = os.environ.get("LOCALAPPDATA", os.path.expanduser("~"))
        settings_dir = Path(app_data) / "TRACK"
    else:
        # Fallback for other platforms
        settings_dir = Path.home() / ".track"
    
    # Create directory if it doesn't exist
    settings_dir.mkdir(parents=True, exist_ok=True)
    return settings_dir / "settings.json"


@dataclass
class Settings:
    """Application settings with sensible defaults."""
    
    # Cursor settings
    cursor_smoothing: float = 0.5  # 0.0 (no smoothing) to 1.0 (max smoothing)
    movement_sensitivity: float = 1.0  # Multiplier for cursor movement
    edge_slowdown_margin: int = 50  # Pixels from edge where slowdown starts
    
    # Gesture thresholds
    left_click_threshold: float = 40.0  # Distance in pixels for pinch detection
    drag_hold_threshold: int = 300  # Milliseconds before drag activates
    double_click_window: int = 500  # Milliseconds for double-click detection
    right_click_hold_duration: int = 400  # Milliseconds for right-click
    
    # Scroll settings
    scroll_sensitivity: float = 1.0  # Multiplier for scroll speed
    scroll_max_speed: float = 50.0  # Maximum scroll speed
    
    # Stability settings
    click_cooldown: int = 200  # Milliseconds between clicks
    gesture_stability_window: int = 100  # Milliseconds for gesture confirmation
    
    # Hand preference
    handedness: str = "right"  # "left" or "right"
    
    # Debug settings
    debug_overlay: bool = False
    show_camera_preview: bool = False
    
    # Hotkey settings
    pause_hotkey: str = "f4"
    
    # Camera settings
    camera_index: int = 0
    camera_width: int = 640
    camera_height: int = 480
    target_fps: int = 30
    
    def to_dict(self) -> dict:
        """Convert settings to dictionary."""
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: dict) -> "Settings":
        """Create settings from dictionary, ignoring unknown keys."""
        valid_keys = {f.name for f in cls.__dataclass_fields__.values()}
        filtered_data = {k: v for k, v in data.items() if k in valid_keys}
        return cls(**filtered_data)


class ConfigManager:
    """Manages application configuration with persistence."""
    
    _instance: Optional["ConfigManager"] = None
    
    def __new__(cls) -> "ConfigManager":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        
        self._initialized = True
        self.settings_path = get_settings_path()
        self.settings = self._load_settings()
        logger.info(f"Configuration loaded from: {self.settings_path}")
    
    def _load_settings(self) -> Settings:
        """Load settings from file, or create defaults if not found."""
        if self.settings_path.exists():
            try:
                with open(self.settings_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                logger.info("Loaded existing settings")
                return Settings.from_dict(data)
            except (json.JSONDecodeError, KeyError, TypeError) as e:
                logger.warning(f"Failed to load settings: {e}. Using defaults.")
                return Settings()
        else:
            logger.info("No settings file found. Creating defaults.")
            return Settings()
    
    def save_settings(self) -> bool:
        """Save current settings to file."""
        try:
            with open(self.settings_path, 'w', encoding='utf-8') as f:
                json.dump(self.settings.to_dict(), f, indent=2)
            logger.info(f"Settings saved to: {self.settings_path}")
            return True
        except (IOError, OSError) as e:
            logger.error(f"Failed to save settings: {e}")
            return False
    
    def update_setting(self, key: str, value) -> bool:
        """Update a single setting and save."""
        if hasattr(self.settings, key):
            setattr(self.settings, key, value)
            return self.save_settings()
        logger.warning(f"Unknown setting: {key}")
        return False
    
    def reset_to_defaults(self) -> None:
        """Reset all settings to defaults."""
        self.settings = Settings()
        self.save_settings()
        logger.info("Settings reset to defaults")
    
    def get_settings_path(self) -> Path:
        """Get the path where settings are stored."""
        return self.settings_path


# Global config instance
config = ConfigManager()
