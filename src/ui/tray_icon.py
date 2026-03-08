"""
System Tray Icon for TRACK
Provides system tray integration with status display and menu.
"""

import logging
import threading
import os
import sys
from pathlib import Path
from typing import Callable, Optional
from enum import Enum

logger = logging.getLogger(__name__)

# Try to import pystray
try:
    import pystray
    from pystray import MenuItem, Menu
    from PIL import Image, ImageDraw
    PYSTRAY_AVAILABLE = True
except ImportError:
    PYSTRAY_AVAILABLE = False
    logger.warning("pystray not available. System tray disabled.")


class AppState(Enum):
    """Application state for tray icon."""
    ACTIVE = "active"
    PAUSED = "paused"
    SEARCHING = "searching"
    STALLED = "stalled"
    NO_CAMERA = "no_camera"


class TrayIcon:
    """
    System tray icon with status display and control menu.
    """
    
    def __init__(
        self,
        on_pause_resume: Callable = None,
        on_settings: Callable = None,
        on_exit: Callable = None,
        app_name: str = "TRACK"
    ):
        if not PYSTRAY_AVAILABLE:
            raise ImportError("pystray is required for system tray functionality")
        
        self._on_pause_resume = on_pause_resume
        self._on_settings = on_settings
        self._on_exit = on_exit
        self._app_name = app_name
        
        self._state = AppState.SEARCHING
        self._paused = False
        self._icon: Optional[pystray.Icon] = None
        self._running = False
    
    def initialize(self) -> bool:
        """
        Initialize the system tray icon.
        
        Returns:
            True if successful
        """
        try:
            # Create icon image
            icon_image = self._create_icon_image()
            
            # Create menu
            menu = Menu(
                MenuItem(
                    lambda: "Resume" if self._paused else "Pause",
                    self._toggle_pause,
                    default=True
                ),
                Menu.SEPARATOR,
                MenuItem("Settings", self._open_settings),
                Menu.SEPARATOR,
                MenuItem("Exit", self._exit_app)
            )
            
            # Create icon
            self._icon = pystray.Icon(
                "track",
                icon_image,
                f"{self._app_name} - Initializing...",
                menu
            )
            
            logger.info("System tray icon initialized")
            return True
            
        except Exception as e:
            logger.error(f"Failed to initialize tray icon: {e}")
            return False
    
    def _create_icon_image(self, size: int = 64) -> 'Image.Image':
        """Create the tray icon image."""
        # Create a new image with transparent background
        image = Image.new('RGBA', (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        
        # Draw a simple "T" or hand shape
        # Main circle
        margin = size // 8
        center = size // 2
        
        # Color based on state
        color = self._get_state_color()
        
        # Draw filled circle
        draw.ellipse(
            [margin, margin, size - margin, size - margin],
            fill=color,
            outline=(255, 255, 255, 200)
        )
        
        # Draw "T" letter
        text_margin = size // 4
        bar_height = size // 6
        stem_width = size // 5
        
        # Top bar
        draw.rectangle(
            [text_margin, text_margin + bar_height // 2, 
             size - text_margin, text_margin + bar_height],
            fill=(255, 255, 255, 255)
        )
        
        # Stem
        stem_left = center - stem_width // 2
        draw.rectangle(
            [stem_left, text_margin + bar_height,
             stem_left + stem_width, size - text_margin],
            fill=(255, 255, 255, 255)
        )
        
        return image
    
    def _get_state_color(self) -> tuple:
        """Get icon color based on current state."""
        colors = {
            AppState.ACTIVE: (0, 200, 100, 255),      # Green
            AppState.PAUSED: (150, 150, 150, 255),    # Gray
            AppState.SEARCHING: (255, 200, 0, 255),   # Yellow
            AppState.STALLED: (255, 100, 0, 255),     # Orange
            AppState.NO_CAMERA: (255, 50, 50, 255)    # Red
        }
        return colors.get(self._state, (100, 100, 100, 255))
    
    def _toggle_pause(self):
        """Toggle pause state."""
        if self._on_pause_resume:
            self._on_pause_resume()
    
    def _open_settings(self):
        """Open settings window."""
        if self._on_settings:
            self._on_settings()
    
    def _exit_app(self):
        """Exit the application."""
        if self._on_exit:
            self._on_exit()
        self.stop()
    
    def run(self):
        """Run the tray icon (blocking)."""
        if self._icon:
            self._running = True
            self._icon.run()
    
    def run_detached(self):
        """Run the tray icon in a background thread."""
        if self._icon:
            self._running = True
            thread = threading.Thread(target=self._icon.run, daemon=True)
            thread.start()
    
    def stop(self):
        """Stop the tray icon."""
        self._running = False
        if self._icon:
            self._icon.stop()
    
    def update_state(self, state: AppState, tooltip: str = None):
        """
        Update the tray icon state.
        
        Args:
            state: New application state
            tooltip: Optional custom tooltip text
        """
        self._state = state
        
        if self._icon:
            # Update icon image
            icon_image = self._create_icon_image()
            self._icon.icon = icon_image
            
            # Update tooltip
            if tooltip:
                self._icon.title = f"{self._app_name} - {tooltip}"
            else:
                state_names = {
                    AppState.ACTIVE: "Tracking Active",
                    AppState.PAUSED: "Paused",
                    AppState.SEARCHING: "Searching for Hand",
                    AppState.STALLED: "Stalled",
                    AppState.NO_CAMERA: "No Camera"
                }
                self._icon.title = f"{self._app_name} - {state_names.get(state, state.value)}"
    
    def set_paused(self, paused: bool):
        """Set the paused state."""
        self._paused = paused
        if paused:
            self.update_state(AppState.PAUSED, "Paused")
        else:
            self.update_state(AppState.SEARCHING, "Resuming...")
    
    @property
    def is_running(self) -> bool:
        """Check if the tray icon is running."""
        return self._running


def create_simple_icon(size: int = 64, color: tuple = (0, 200, 100, 255)) -> 'Image.Image':
    """
    Create a simple icon image.
    
    Args:
        size: Icon size in pixels
        color: RGBA color tuple
    
    Returns:
        PIL Image object
    """
    image = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    
    margin = size // 8
    draw.ellipse(
        [margin, margin, size - margin, size - margin],
        fill=color,
        outline=(255, 255, 255, 200)
    )
    
    return image
