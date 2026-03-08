"""
Gesture Recognition Engine for TRACK
Recognizes hand gestures for mouse actions.
"""

import time
import numpy as np
import logging
from typing import Optional, Tuple, List
from dataclasses import dataclass, field
from enum import Enum, auto
from collections import deque

from .hand_tracker import HandData, HandLandmark, calculate_distance, is_finger_extended

logger = logging.getLogger(__name__)


class GestureType(Enum):
    """Supported gesture types."""
    NONE = auto()
    CURSOR_ONLY = auto()  # Just moving, no gesture
    PINCH = auto()  # Thumb + Middle finger pinch (for click/drag)
    THUMBS_UP = auto()  # Thumbs up gesture (for right click)
    TWO_FINGER_UP = auto()  # Index + Middle up (scroll up)
    TWO_FINGER_DOWN = auto()  # Index + Middle down (scroll down)
    SCROLL = auto()  # General scroll gesture


class GestureState(Enum):
    """State of a gesture."""
    INACTIVE = auto()
    DETECTED = auto()
    HELD = auto()
    RELEASED = auto()


@dataclass
class GestureEvent:
    """Represents a detected gesture event."""
    gesture_type: GestureType
    state: GestureState
    timestamp: float
    duration: float = 0.0  # Duration in milliseconds if held
    velocity: float = 0.0  # Movement velocity
    delta: Tuple[float, float] = (0.0, 0.0)  # Movement delta for scroll


@dataclass
class GestureConfig:
    """Configuration for gesture recognition."""
    # Pinch detection
    pinch_threshold: float = 0.08  # Normalized distance for pinch detection
    pinch_stability_window: int = 100  # Milliseconds to confirm pinch
    
    # Double click timing
    double_click_window: int = 500  # Milliseconds between clicks
    
    # Drag hold threshold
    drag_hold_threshold: int = 300  # Milliseconds before drag activates
    
    # Right click
    right_click_hold_duration: int = 400  # Milliseconds for right click
    thumbs_up_threshold: float = 0.15  # Threshold for thumbs up detection
    
    # Scroll
    scroll_threshold: float = 0.05  # Movement threshold for scroll
    scroll_velocity_scale: float = 10.0  # Scale factor for scroll speed
    
    # Click cooldown
    click_cooldown: int = 200  # Milliseconds between clicks


class GestureEngine:
    """
    Gesture recognition engine for hand tracking.
    
    Gesture Map:
    - Cursor Movement: Index fingertip only
    - Left Click: Thumb + Middle-finger pinch (quick)
    - Double Click: Two quick pinches
    - Drag: Thumb + Middle-finger pinch and hold
    - Right Click: Thumbs-up hold
    - Scroll Up: Two-finger up gesture
    - Scroll Down: Two-finger down gesture
    """
    
    def __init__(self, config: GestureConfig = None):
        self.config = config or GestureConfig()
        
        # Pinch tracking
        self._pinch_start_time: Optional[float] = None
        self._pinch_active: bool = False
        self._last_pinch_time: float = 0
        self._pinch_count: int = 0
        
        # Thumbs up tracking
        self._thumbs_up_start_time: Optional[float] = None
        self._thumbs_up_active: bool = False
        
        # Scroll tracking
        self._scroll_start_pos: Optional[Tuple[float, float]] = None
        self._scroll_active: bool = False
        self._scroll_history: deque = deque(maxlen=10)  # Track recent scroll positions
        
        # General tracking
        self._last_gesture: GestureType = GestureType.NONE
        self._last_hand_pos: Optional[Tuple[float, float]] = None
        self._last_timestamp: float = 0
        
        # Gesture history for smoothing
        self._gesture_history: deque = deque(maxlen=5)
        
        # Cooldown
        self._last_action_time: float = 0
    
    def process(self, hand_data: HandData) -> GestureEvent:
        """
        Process hand data and detect gestures.
        
        Args:
            hand_data: Current hand tracking data
        
        Returns:
            GestureEvent describing the detected gesture
        """
        timestamp = time.time()
        
        # Get key landmarks
        thumb_tip = hand_data.get_landmark(HandLandmark.THUMB_TIP)
        index_tip = hand_data.get_landmark(HandLandmark.INDEX_TIP)
        middle_tip = hand_data.get_landmark(HandLandmark.MIDDLE_TIP)
        ring_tip = hand_data.get_landmark(HandLandmark.RING_TIP)
        wrist = hand_data.get_landmark(HandLandmark.WRIST)
        
        # Check finger extension states
        index_extended = is_finger_extended(hand_data, 'index')
        middle_extended = is_finger_extended(hand_data, 'middle')
        ring_extended = is_finger_extended(hand_data, 'ring')
        pinky_extended = is_finger_extended(hand_data, 'pinky')
        thumb_extended = is_finger_extended(hand_data, 'thumb')
        
        # Calculate key distances
        pinch_distance = calculate_distance(
            (thumb_tip[0], thumb_tip[1]),
            (middle_tip[0], middle_tip[1])
        )
        
        # Detect gestures in priority order
        
        # 1. Check for pinch gesture (click/drag)
        pinch_event = self._detect_pinch(pinch_distance, timestamp)
        if pinch_event is not None:
            self._last_gesture = pinch_event.gesture_type
            self._last_timestamp = timestamp
            self._last_hand_pos = (index_tip[0], index_tip[1])
            return pinch_event
        
        # 2. Check for thumbs up (right click)
        thumbs_up_event = self._detect_thumbs_up(
            thumb_tip, wrist, thumb_extended,
            index_extended, middle_extended, ring_extended, pinky_extended,
            timestamp
        )
        if thumbs_up_event is not None:
            self._last_gesture = thumbs_up_event.gesture_type
            self._last_timestamp = timestamp
            return thumbs_up_event
        
        # 3. Check for scroll gesture
        scroll_event = self._detect_scroll(
            index_tip, middle_tip, index_extended, middle_extended,
            ring_extended, pinky_extended, timestamp
        )
        if scroll_event is not None:
            self._last_gesture = scroll_event.gesture_type
            self._last_timestamp = timestamp
            self._last_hand_pos = (index_tip[0], index_tip[1])
            return scroll_event
        
        # 4. Default - cursor only
        self._last_gesture = GestureType.CURSOR_ONLY
        self._last_timestamp = timestamp
        self._last_hand_pos = (index_tip[0], index_tip[1])
        
        return GestureEvent(
            gesture_type=GestureType.CURSOR_ONLY,
            state=GestureState.INACTIVE,
            timestamp=timestamp
        )
    
    def _detect_pinch(self, distance: float, timestamp: float) -> Optional[GestureEvent]:
        """Detect pinch gesture for click/drag."""
        is_pinching = distance < self.config.pinch_threshold
        
        if is_pinching:
            if not self._pinch_active:
                # Start of pinch
                self._pinch_active = True
                self._pinch_start_time = timestamp
                return GestureEvent(
                    gesture_type=GestureType.PINCH,
                    state=GestureState.DETECTED,
                    timestamp=timestamp
                )
            else:
                # Pinch held
                duration_ms = (timestamp - self._pinch_start_time) * 1000
                return GestureEvent(
                    gesture_type=GestureType.PINCH,
                    state=GestureState.HELD,
                    timestamp=timestamp,
                    duration=duration_ms
                )
        else:
            if self._pinch_active:
                # Pinch released
                duration_ms = (timestamp - self._pinch_start_time) * 1000 if self._pinch_start_time else 0
                self._pinch_active = False
                
                event = GestureEvent(
                    gesture_type=GestureType.PINCH,
                    state=GestureState.RELEASED,
                    timestamp=timestamp,
                    duration=duration_ms
                )
                
                self._pinch_start_time = None
                return event
        
        return None
    
    def _detect_thumbs_up(
        self,
        thumb_tip: Tuple[float, float, float],
        wrist: Tuple[float, float, float],
        thumb_extended: bool,
        index_extended: bool,
        middle_extended: bool,
        ring_extended: bool,
        pinky_extended: bool,
        timestamp: float
    ) -> Optional[GestureEvent]:
        """Detect thumbs up gesture for right click."""
        # Thumbs up: thumb extended, other fingers closed
        is_thumbs_up = (
            thumb_extended and
            not index_extended and
            not middle_extended and
            not ring_extended and
            not pinky_extended and
            thumb_tip[1] < wrist[1]  # Thumb above wrist
        )
        
        if is_thumbs_up:
            if not self._thumbs_up_active:
                self._thumbs_up_active = True
                self._thumbs_up_start_time = timestamp
                return GestureEvent(
                    gesture_type=GestureType.THUMBS_UP,
                    state=GestureState.DETECTED,
                    timestamp=timestamp
                )
            else:
                duration_ms = (timestamp - self._thumbs_up_start_time) * 1000
                return GestureEvent(
                    gesture_type=GestureType.THUMBS_UP,
                    state=GestureState.HELD,
                    timestamp=timestamp,
                    duration=duration_ms
                )
        else:
            if self._thumbs_up_active:
                self._thumbs_up_active = False
                self._thumbs_up_start_time = None
                return GestureEvent(
                    gesture_type=GestureType.THUMBS_UP,
                    state=GestureState.RELEASED,
                    timestamp=timestamp
                )
        
        return None
    
    def _detect_scroll(
        self,
        index_tip: Tuple[float, float, float],
        middle_tip: Tuple[float, float, float],
        index_extended: bool,
        middle_extended: bool,
        ring_extended: bool,
        pinky_extended: bool,
        timestamp: float
    ) -> Optional[GestureEvent]:
        """Detect two-finger scroll gesture."""
        # Scroll gesture: index and middle extended, ring and pinky closed
        is_scroll_gesture = (
            index_extended and
            middle_extended and
            not ring_extended and
            not pinky_extended
        )
        
        if is_scroll_gesture:
            # Calculate midpoint of index and middle fingers
            current_pos = (
                (index_tip[0] + middle_tip[0]) / 2,
                (index_tip[1] + middle_tip[1]) / 2
            )
            
            if not self._scroll_active:
                self._scroll_active = True
                self._scroll_start_pos = current_pos
                self._scroll_history.clear()
                self._scroll_history.append((current_pos, timestamp))
                return GestureEvent(
                    gesture_type=GestureType.SCROLL,
                    state=GestureState.DETECTED,
                    timestamp=timestamp
                )
            else:
                # Calculate scroll delta
                if self._last_hand_pos is not None:
                    delta_y = current_pos[1] - self._last_hand_pos[1]
                    delta_x = current_pos[0] - self._last_hand_pos[0]
                    
                    # Add to history for velocity calculation
                    self._scroll_history.append((current_pos, timestamp))
                    
                    # Calculate velocity
                    velocity = self._calculate_scroll_velocity()
                    
                    # Determine direction
                    gesture_type = GestureType.SCROLL
                    if abs(delta_y) > abs(delta_x):
                        if delta_y < 0:
                            gesture_type = GestureType.TWO_FINGER_UP
                        else:
                            gesture_type = GestureType.TWO_FINGER_DOWN
                    
                    return GestureEvent(
                        gesture_type=gesture_type,
                        state=GestureState.HELD,
                        timestamp=timestamp,
                        delta=(delta_x, delta_y),
                        velocity=velocity
                    )
        else:
            if self._scroll_active:
                self._scroll_active = False
                self._scroll_start_pos = None
                self._scroll_history.clear()
                return GestureEvent(
                    gesture_type=GestureType.SCROLL,
                    state=GestureState.RELEASED,
                    timestamp=timestamp
                )
        
        return None
    
    def _calculate_scroll_velocity(self) -> float:
        """Calculate scroll velocity from history."""
        if len(self._scroll_history) < 2:
            return 0.0
        
        # Calculate velocity from recent samples
        velocities = []
        for i in range(1, len(self._scroll_history)):
            pos1, t1 = self._scroll_history[i - 1]
            pos2, t2 = self._scroll_history[i]
            dt = t2 - t1
            if dt > 0:
                dy = pos2[1] - pos1[1]
                velocities.append(abs(dy) / dt)
        
        return np.mean(velocities) if velocities else 0.0
    
    def check_double_click(self, timestamp: float) -> bool:
        """
        Check if the current pinch is a double-click.
        Must be called after a pinch release.
        
        Args:
            timestamp: Current timestamp
        
        Returns:
            True if this is a double-click
        """
        if self._last_pinch_time > 0:
            time_since_last = (timestamp - self._last_pinch_time) * 1000
            if time_since_last < self.config.double_click_window:
                self._last_pinch_time = timestamp
                self._pinch_count = 0
                return True
        
        self._last_pinch_time = timestamp
        return False
    
    def is_in_cooldown(self, timestamp: float) -> bool:
        """Check if we're in click cooldown period."""
        if self._last_action_time > 0:
            time_since = (timestamp - self._last_action_time) * 1000
            return time_since < self.config.click_cooldown
        return False
    
    def record_action(self, timestamp: float):
        """Record an action timestamp for cooldown."""
        self._last_action_time = timestamp
    
    def reset(self):
        """Reset all gesture state."""
        self._pinch_start_time = None
        self._pinch_active = False
        self._last_pinch_time = 0
        self._pinch_count = 0
        self._thumbs_up_start_time = None
        self._thumbs_up_active = False
        self._scroll_start_pos = None
        self._scroll_active = False
        self._scroll_history.clear()
        self._last_gesture = GestureType.NONE
        self._last_hand_pos = None
        self._last_timestamp = 0
        self._gesture_history.clear()
        self._last_action_time = 0
        logger.debug("Gesture engine reset")
    
    @property
    def current_gesture(self) -> GestureType:
        """Get the currently active gesture."""
        return self._last_gesture
    
    @property
    def is_pinching(self) -> bool:
        """Check if pinch gesture is currently active."""
        return self._pinch_active
    
    @property
    def is_dragging(self) -> bool:
        """Check if we're in drag mode (pinch held long enough)."""
        if self._pinch_active and self._pinch_start_time:
            duration = (time.time() - self._pinch_start_time) * 1000
            return duration >= self.config.drag_hold_threshold
        return False
