"""
Hotkey Support Module for TRACK
Handles global hotkey registration and callbacks.
"""

import logging
import threading
from typing import Callable, Dict, Optional
from dataclasses import dataclass

logger = logging.getLogger(__name__)

# Try to import keyboard library
try:
    import keyboard
    KEYBOARD_AVAILABLE = True
except ImportError:
    KEYBOARD_AVAILABLE = False
    logger.warning("keyboard library not available. Hotkey support disabled.")


@dataclass
class HotkeyInfo:
    """Information about a registered hotkey."""
    key: str
    callback: Callable
    description: str


class HotkeyManager:
    """
    Manages global hotkeys for the application.
    
    Supports:
    - Pause/Resume: F4 (configurable)
    - Additional custom hotkeys
    """
    
    def __init__(self):
        self._hotkeys: Dict[str, HotkeyInfo] = {}
        self._enabled = True
        self._lock = threading.Lock()
        self._initialized = False
    
    def initialize(self) -> bool:
        """
        Initialize the hotkey system.
        
        Returns:
            True if successful
        """
        if not KEYBOARD_AVAILABLE:
            logger.warning("Cannot initialize hotkeys - keyboard library unavailable")
            return False
        
        try:
            self._initialized = True
            logger.info("Hotkey system initialized")
            return True
        except Exception as e:
            logger.error(f"Failed to initialize hotkey system: {e}")
            return False
    
    def register(self, key: str, callback: Callable, description: str = "") -> bool:
        """
        Register a hotkey.
        
        Args:
            key: Key combination (e.g., "f4", "ctrl+shift+p")
            callback: Function to call when hotkey is pressed
            description: Description of the hotkey
        
        Returns:
            True if registration successful
        """
        if not KEYBOARD_AVAILABLE:
            logger.warning(f"Cannot register hotkey '{key}' - keyboard library unavailable")
            return False
        
        with self._lock:
            if key in self._hotkeys:
                logger.warning(f"Hotkey '{key}' already registered, replacing")
                self.unregister(key)
            
            try:
                # Normalize key name
                normalized_key = key.lower().strip()
                
                # Store hotkey info
                self._hotkeys[normalized_key] = HotkeyInfo(
                    key=normalized_key,
                    callback=callback,
                    description=description
                )
                
                # Register with keyboard library
                keyboard.add_hotkey(normalized_key, self._create_callback(normalized_key))
                
                logger.info(f"Registered hotkey: {normalized_key} ({description})")
                return True
                
            except Exception as e:
                logger.error(f"Failed to register hotkey '{key}': {e}")
                return False
    
    def _create_callback(self, key: str):
        """Create a callback wrapper for a hotkey."""
        def wrapper():
            if not self._enabled:
                return
            
            with self._lock:
                if key in self._hotkeys:
                    info = self._hotkeys[key]
                    try:
                        info.callback()
                    except Exception as e:
                        logger.error(f"Hotkey callback error for '{key}': {e}")
        
        return wrapper
    
    def unregister(self, key: str) -> bool:
        """
        Unregister a hotkey.
        
        Args:
            key: Key combination to unregister
        
        Returns:
            True if unregistration successful
        """
        if not KEYBOARD_AVAILABLE:
            return False
        
        with self._lock:
            normalized_key = key.lower().strip()
            
            if normalized_key not in self._hotkeys:
                return False
            
            try:
                keyboard.remove_hotkey(normalized_key)
                del self._hotkeys[normalized_key]
                logger.info(f"Unregistered hotkey: {normalized_key}")
                return True
                
            except Exception as e:
                logger.error(f"Failed to unregister hotkey '{key}': {e}")
                return False
    
    def unregister_all(self):
        """Unregister all hotkeys."""
        if not KEYBOARD_AVAILABLE:
            return
        
        with self._lock:
            for key in list(self._hotkeys.keys()):
                try:
                    keyboard.remove_hotkey(key)
                except Exception:
                    pass
            
            self._hotkeys.clear()
            logger.info("All hotkeys unregistered")
    
    def enable(self):
        """Enable hotkey processing."""
        self._enabled = True
        logger.debug("Hotkeys enabled")
    
    def disable(self):
        """Disable hotkey processing."""
        self._enabled = False
        logger.debug("Hotkeys disabled")
    
    @property
    def enabled(self) -> bool:
        """Check if hotkeys are enabled."""
        return self._enabled
    
    def get_registered_hotkeys(self) -> Dict[str, str]:
        """
        Get all registered hotkeys.
        
        Returns:
            Dictionary of key -> description
        """
        return {key: info.description for key, info in self._hotkeys.items()}
    
    def dispose(self):
        """Clean up hotkey resources."""
        self.unregister_all()
        self._initialized = False
        logger.info("Hotkey manager disposed")


class PauseHandler:
    """
    Handles pause/resume functionality with callbacks.
    """
    
    def __init__(self, on_pause: Callable = None, on_resume: Callable = None):
        self._paused = False
        self._on_pause = on_pause
        self._on_resume = on_resume
    
    def toggle(self):
        """Toggle pause state."""
        if self._paused:
            self.resume()
        else:
            self.pause()
    
    def pause(self):
        """Pause the application."""
        if not self._paused:
            self._paused = True
            logger.info("Application paused")
            if self._on_pause:
                try:
                    self._on_pause()
                except Exception as e:
                    logger.error(f"Pause callback error: {e}")
    
    def resume(self):
        """Resume the application."""
        if self._paused:
            self._paused = False
            logger.info("Application resumed")
            if self._on_resume:
                try:
                    self._on_resume()
                except Exception as e:
                    logger.error(f"Resume callback error: {e}")
    
    @property
    def is_paused(self) -> bool:
        """Check if application is paused."""
        return self._paused
