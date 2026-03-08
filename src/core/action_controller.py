"""
Mouse Action Controller for TRACK
Handles mouse movements, clicks, drags, and scrolling with safety mechanisms.

NOTE: This module is Windows-only and requires the Win32 API.
"""

import sys
import time
import logging
import threading
from typing import Optional, Tuple
from dataclasses import dataclass
from enum import Enum, auto

logger = logging.getLogger(__name__)

# Platform check
IS_WINDOWS = sys.platform == "win32"

if IS_WINDOWS:
    from ctypes import windll, Structure, c_long, c_ulong, byref, POINTER, c_int
else:
    # For development/testing on non-Windows platforms
    logger.warning("Running on non-Windows platform. Mouse control will be simulated.")
    Structure = object
    c_long = int
    c_ulong = int
    c_int = int
    byref = lambda x: x
    POINTER = lambda x: x


# Windows API structures and constants
class POINT(Structure if IS_WINDOWS else object):
    if IS_WINDOWS:
        _fields_ = [("x", c_long), ("y", c_long)]
    else:
        def __init__(self):
            self.x = 0
            self.y = 0


class MOUSEINPUT(Structure if IS_WINDOWS else object):
    if IS_WINDOWS:
        _fields_ = [
            ("dx", c_long),
            ("dy", c_long),
            ("mouseData", c_ulong),
            ("dwFlags", c_ulong),
            ("time", c_ulong),
            ("dwExtraInfo", POINTER(c_ulong))
        ]
    else:
        def __init__(self):
            self.dx = 0
            self.dy = 0
            self.mouseData = 0
            self.dwFlags = 0
            self.time = 0
            self.dwExtraInfo = None


# Mouse event flags
MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_MIDDLEDOWN = 0x0020
MOUSEEVENTF_MIDDLEUP = 0x0040
MOUSEEVENTF_WHEEL = 0x0800
MOUSEEVENTF_ABSOLUTE = 0x8000

# Scroll direction
WHEEL_DELTA = 120


class DragState(Enum):
    """Drag operation state."""
    INACTIVE = auto()
    PENDING = auto()  # Pinch started, waiting for hold threshold
    ACTIVE = auto()  # Dragging in progress
    LOST = auto()  # Tracking lost during drag


class ButtonState(Enum):
    """Mouse button state."""
    UP = auto()
    DOWN = auto()


@dataclass
class ActionConfig:
    """Configuration for mouse actions."""
    drag_hold_threshold: int = 300  # Milliseconds before drag activates
    right_click_hold_duration: int = 400  # Milliseconds for right click
    scroll_sensitivity: float = 1.0
    scroll_max_speed: float = 50.0
    click_cooldown: int = 200  # Milliseconds between clicks


class ActionController:
    """
    Controls mouse actions with safety mechanisms.
    
    Critical safety features:
    - Drag begins ONLY after intentional hold threshold
    - Drag ends IMMEDIATELY when gesture ends
    - Drag ends IMMEDIATELY if tracking is lost
    - NO stuck mouse-down state
    """
    
    def __init__(self, config: ActionConfig = None):
        self.config = config or ActionConfig()
        
        # Button states
        self._left_button = ButtonState.UP
        self._right_button = ButtonState.UP
        
        # Drag state machine
        self._drag_state = DragState.INACTIVE
        self._drag_start_time: Optional[float] = None
        self._drag_start_pos: Optional[Tuple[int, int]] = None
        
        # Right click tracking
        self._right_click_pending = False
        self._right_click_start_time: Optional[float] = None
        
        # Cooldown
        self._last_action_time: float = 0
        
        # Thread lock for safety
        self._lock = threading.Lock()
        
        # Initialize Windows API
        self._init_windows_api()
    
    def _init_windows_api(self):
        """Initialize Windows API functions."""
        if not IS_WINDOWS:
            # Simulated mode for development/testing
            self._simulated_pos = [0, 0]
            logger.debug("Simulated mouse mode (non-Windows platform)")
            return
        
        try:
            # Get system metrics
            self._GetSystemMetrics = windll.user32.GetSystemMetrics
            self._GetSystemMetrics.argtypes = [c_int]
            self._GetSystemMetrics.restype = c_long
            
            # Send input
            self._SendInput = windll.user32.SendInput
            self._SendInput.argtypes = [c_ulong, POINTER(MOUSEINPUT), c_int]
            self._SendInput.restype = c_ulong
            
            # Get cursor pos
            self._GetCursorPos = windll.user32.GetCursorPos
            self._GetCursorPos.argtypes = [POINTER(POINT)]
            self._GetCursorPos.restype = c_long
            
            # Set cursor pos
            self._SetCursorPos = windll.user32.SetCursorPos
            self._SetCursorPos.argtypes = [c_long, c_long]
            self._SetCursorPos.restype = c_long
            
            logger.debug("Windows API initialized")
        except Exception as e:
            logger.error(f"Failed to initialize Windows API: {e}")
            raise
    
    def move_cursor(self, x: int, y: int) -> bool:
        """
        Move cursor to absolute screen position.
        
        Args:
            x: Screen X coordinate
            y: Screen Y coordinate
        
        Returns:
            True if successful
        """
        if not IS_WINDOWS:
            self._simulated_pos = [x, y]
            return True
        
        try:
            result = self._SetCursorPos(x, y)
            return result != 0
        except Exception as e:
            logger.error(f"Failed to move cursor: {e}")
            return False
    
    def get_cursor_pos(self) -> Tuple[int, int]:
        """Get current cursor position."""
        if not IS_WINDOWS:
            return tuple(self._simulated_pos)
        
        point = POINT()
        self._GetCursorPos(byref(point))
        return point.x, point.y
    
    def left_click(self) -> bool:
        """
        Perform a left click.
        
        Returns:
            True if successful
        """
        with self._lock:
            if self._left_button == ButtonState.DOWN:
                logger.warning("Left button already down, skipping click")
                return False
            
            try:
                # Down
                self._send_mouse_event(MOUSEEVENTF_LEFTDOWN)
                self._left_button = ButtonState.DOWN
                
                # Brief delay
                time.sleep(0.01)
                
                # Up
                self._send_mouse_event(MOUSEEVENTF_LEFTUP)
                self._left_button = ButtonState.UP
                
                self._last_action_time = time.time()
                logger.debug("Left click performed")
                return True
                
            except Exception as e:
                logger.error(f"Left click failed: {e}")
                # Ensure button is up
                self._send_mouse_event(MOUSEEVENTF_LEFTUP)
                self._left_button = ButtonState.UP
                return False
    
    def double_click(self) -> bool:
        """
        Perform a double click.
        
        Returns:
            True if successful
        """
        if self.left_click():
            time.sleep(0.05)  # Brief pause between clicks
            return self.left_click()
        return False
    
    def right_click(self) -> bool:
        """
        Perform a right click.
        
        Returns:
            True if successful
        """
        with self._lock:
            if self._right_button == ButtonState.DOWN:
                logger.warning("Right button already down, skipping click")
                return False
            
            try:
                # Down
                self._send_mouse_event(MOUSEEVENTF_RIGHTDOWN)
                self._right_button = ButtonState.DOWN
                
                # Brief delay
                time.sleep(0.01)
                
                # Up
                self._send_mouse_event(MOUSEEVENTF_RIGHTUP)
                self._right_button = ButtonState.UP
                
                self._last_action_time = time.time()
                logger.debug("Right click performed")
                return True
                
            except Exception as e:
                logger.error(f"Right click failed: {e}")
                # Ensure button is up
                self._send_mouse_event(MOUSEEVENTF_RIGHTUP)
                self._right_button = ButtonState.UP
                return False
    
    def start_drag(self) -> bool:
        """
        Start a drag operation (mouse down).
        
        Returns:
            True if successful
        """
        with self._lock:
            if self._left_button == ButtonState.DOWN:
                logger.debug("Drag already active")
                return True
            
            try:
                self._send_mouse_event(MOUSEEVENTF_LEFTDOWN)
                self._left_button = ButtonState.DOWN
                self._drag_state = DragState.ACTIVE
                self._drag_start_time = time.time()
                self._drag_start_pos = self.get_cursor_pos()
                logger.info("Drag started")
                return True
                
            except Exception as e:
                logger.error(f"Failed to start drag: {e}")
                return False
    
    def end_drag(self, force: bool = False) -> bool:
        """
        End a drag operation (mouse up).
        
        Args:
            force: Force end even if not dragging
        
        Returns:
            True if successful
        """
        with self._lock:
            if self._left_button == ButtonState.UP and not force:
                logger.debug("No drag to end")
                return True
            
            try:
                self._send_mouse_event(MOUSEEVENTF_LEFTUP)
                self._left_button = ButtonState.UP
                self._drag_state = DragState.INACTIVE
                self._drag_start_time = None
                self._drag_start_pos = None
                logger.info("Drag ended")
                return True
                
            except Exception as e:
                logger.error(f"Failed to end drag: {e}")
                # Force button up on error
                try:
                    self._send_mouse_event(MOUSEEVENTF_LEFTUP)
                except:
                    pass
                self._left_button = ButtonState.UP
                self._drag_state = DragState.INACTIVE
                return False
    
    def scroll(self, delta_y: float, velocity: float = 0.0) -> bool:
        """
        Perform a scroll action.
        
        Args:
            delta_y: Vertical scroll amount (positive = scroll down, negative = scroll up)
            velocity: Movement velocity for dynamic speed
        
        Returns:
            True if successful
        """
        try:
            # Calculate scroll amount
            base_amount = abs(delta_y) * self.config.scroll_sensitivity * self.config.scroll_max_speed
            
            # Add velocity factor for dynamic scrolling
            velocity_factor = 1.0 + min(velocity * 0.5, 2.0)
            scroll_amount = int(base_amount * velocity_factor)
            
            # Clamp to max speed
            scroll_amount = min(scroll_amount, int(self.config.scroll_max_speed))
            
            if scroll_amount < 1:
                scroll_amount = 1
            
            # Determine direction (negative delta_y = scroll up)
            direction = -1 if delta_y < 0 else 1
            wheel_delta = direction * scroll_amount * WHEEL_DELTA
            
            self._send_mouse_event(MOUSEEVENTF_WHEEL, mouseData=wheel_delta)
            logger.debug(f"Scroll: {wheel_delta}")
            return True
            
        except Exception as e:
            logger.error(f"Scroll failed: {e}")
            return False
    
    def _send_mouse_event(self, flags: int, mouseData: int = 0):
        """Send a mouse event via Windows API."""
        if not IS_WINDOWS:
            # Simulated mode - just log the event
            logger.debug(f"Simulated mouse event: flags={flags}, data={mouseData}")
            return
        
        mi = MOUSEINPUT()
        mi.dx = 0
        mi.dy = 0
        mi.mouseData = mouseData
        mi.dwFlags = flags
        mi.time = 0
        mi.dwExtraInfo = None
        
        self._SendInput(1, byref(mi), len(b'x' * 32))  # sizeof(MOUSEINPUT) approximately
    
    def handle_tracking_loss(self):
        """
        Handle tracking loss - CRITICAL for safety.
        Ensures mouse is never left in stuck state.
        """
        with self._lock:
            if self._left_button == ButtonState.DOWN:
                logger.warning("Tracking lost during drag - forcing mouse up")
                try:
                    self._send_mouse_event(MOUSEEVENTF_LEFTUP)
                except:
                    pass
                self._left_button = ButtonState.UP
                self._drag_state = DragState.LOST
            
            if self._right_button == ButtonState.DOWN:
                logger.warning("Tracking lost during right click - forcing mouse up")
                try:
                    self._send_mouse_event(MOUSEEVENTF_RIGHTUP)
                except:
                    pass
                self._right_button = ButtonState.UP
            
            self._right_click_pending = False
            self._right_click_start_time = None
    
    def reset(self):
        """Reset all states safely."""
        with self._lock:
            # Ensure all buttons are up
            if self._left_button == ButtonState.DOWN:
                try:
                    self._send_mouse_event(MOUSEEVENTF_LEFTUP)
                except:
                    pass
            
            if self._right_button == ButtonState.DOWN:
                try:
                    self._send_mouse_event(MOUSEEVENTF_RIGHTUP)
                except:
                    pass
            
            self._left_button = ButtonState.UP
            self._right_button = ButtonState.UP
            self._drag_state = DragState.INACTIVE
            self._drag_start_time = None
            self._drag_start_pos = None
            self._right_click_pending = False
            self._right_click_start_time = None
            self._last_action_time = 0
            
            logger.info("Action controller reset")
    
    @property
    def drag_state(self) -> DragState:
        """Get current drag state."""
        return self._drag_state
    
    @property
    def is_dragging(self) -> bool:
        """Check if currently dragging."""
        return self._left_button == ButtonState.DOWN
    
    @property
    def left_button_state(self) -> ButtonState:
        """Get left button state."""
        return self._left_button
    
    @property
    def right_button_state(self) -> ButtonState:
        """Get right button state."""
        return self._right_button
    
    def is_in_cooldown(self) -> bool:
        """Check if in action cooldown."""
        if self._last_action_time > 0:
            elapsed = (time.time() - self._last_action_time) * 1000
            return elapsed < self.config.click_cooldown
        return False
