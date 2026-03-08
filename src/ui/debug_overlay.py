"""
Debug Overlay for TRACK
Provides on-screen display of tracking and gesture information.
"""

import cv2
import numpy as np
import logging
import time
from typing import Optional, Tuple, List
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)


@dataclass
class DebugInfo:
    """Debug information to display."""
    # Performance
    camera_fps: float = 0.0
    processing_fps: float = 0.0
    
    # Tracking state
    tracking_state: str = "SEARCHING"
    hand_detected: bool = False
    confidence: float = 0.0
    
    # Gesture info
    current_gesture: str = "NONE"
    gesture_state: str = "INACTIVE"
    gesture_duration: float = 0.0
    
    # Mouse state
    left_button: str = "UP"
    right_button: str = "UP"
    drag_state: str = "INACTIVE"
    
    # Scroll
    scroll_active: bool = False
    scroll_direction: str = ""
    
    # Smoothing
    smoothing_strength: float = 0.0
    cursor_velocity: float = 0.0
    
    # Position
    cursor_position: Tuple[int, int] = (0, 0)
    hand_position: Tuple[float, float] = (0.0, 0.0)
    
    # Recovery
    last_recovery: str = ""


class DebugOverlay:
    """
    On-screen debug overlay for development and troubleshooting.
    """
    
    def __init__(
        self,
        enabled: bool = False,
        font_scale: float = 0.5,
        font_color: Tuple[int, int, int] = (0, 255, 0),
        bg_color: Tuple[int, int, int] = (0, 0, 0),
        line_height: int = 20
    ):
        self.enabled = enabled
        self.font_scale = font_scale
        self.font_color = font_color
        self.bg_color = bg_color
        self.line_height = line_height
        self.font = cv2.FONT_HERSHEY_SIMPLEX
    
    def draw(
        self,
        frame: np.ndarray,
        info: DebugInfo,
        hand_landmarks: Optional[List[Tuple[int, int, int]]] = None
    ) -> np.ndarray:
        """
        Draw debug overlay on a frame.
        
        Args:
            frame: BGR image to draw on
            info: Debug information
            hand_landmarks: Optional list of hand landmark positions
        
        Returns:
            Frame with overlay drawn
        """
        if not self.enabled:
            return frame
        
        output = frame.copy()
        
        # Draw background panel
        panel_width = 280
        panel_height = self.line_height * 16 + 20
        cv2.rectangle(
            output,
            (0, 0),
            (panel_width, panel_height),
            self.bg_color,
            -1
        )
        cv2.rectangle(
            output,
            (0, 0),
            (panel_width, panel_height),
            self.font_color,
            1
        )
        
        # Draw info lines
        y = 25
        lines = self._format_info_lines(info)
        
        for line in lines:
            cv2.putText(
                output,
                line,
                (10, y),
                self.font,
                self.font_scale,
                self.font_color,
                1,
                cv2.LINE_AA
            )
            y += self.line_height
        
        # Draw hand landmarks if available
        if hand_landmarks:
            output = self._draw_hand_landmarks(output, hand_landmarks)
        
        return output
    
    def _format_info_lines(self, info: DebugInfo) -> List[str]:
        """Format debug info into display lines."""
        lines = [
            f"FPS: Cam={info.camera_fps:.1f} Proc={info.processing_fps:.1f}",
            f"State: {info.tracking_state}",
            f"Hand: {'Detected' if info.hand_detected else 'None'} ({info.confidence:.2f})",
            f"Gesture: {info.current_gesture} [{info.gesture_state}]",
            f"Duration: {info.gesture_duration:.0f}ms",
            f"LMB: {info.left_button} | RMB: {info.right_button}",
            f"Drag: {info.drag_state}",
            f"Scroll: {'Active' if info.scroll_active else 'None'} {info.scroll_direction}",
            f"Smooth: {info.smoothing_strength:.2f}",
            f"Velocity: {info.cursor_velocity:.1f}",
            f"Cursor: ({info.cursor_position[0]}, {info.cursor_position[1]})",
            f"Hand: ({info.hand_position[0]:.3f}, {info.hand_position[1]:.3f})",
        ]
        
        if info.last_recovery:
            lines.append(f"Recovery: {info.last_recovery}")
        
        return lines
    
    def _draw_hand_landmarks(
        self,
        frame: np.ndarray,
        landmarks: List[Tuple[int, int, int]]
    ) -> np.ndarray:
        """Draw hand landmark skeleton."""
        # Define hand connections for skeleton
        connections = [
            (0, 1), (1, 2), (2, 3), (3, 4),  # Thumb
            (0, 5), (5, 6), (6, 7), (7, 8),  # Index
            (0, 9), (9, 10), (10, 11), (11, 12),  # Middle
            (0, 13), (13, 14), (14, 15), (15, 16),  # Ring
            (0, 17), (17, 18), (18, 19), (19, 20),  # Pinky
            (5, 9), (9, 13), (13, 17)  # Palm
        ]
        
        # Draw connections
        for start_idx, end_idx in connections:
            if start_idx < len(landmarks) and end_idx < len(landmarks):
                start = landmarks[start_idx]
                end = landmarks[end_idx]
                cv2.line(
                    frame,
                    (start[0], start[1]),
                    (end[0], end[1]),
                    (255, 200, 0),
                    2
                )
        
        # Draw landmark points
        for i, (x, y, z) in enumerate(landmarks):
            # Highlight fingertips
            if i in [4, 8, 12, 16, 20]:
                color = (0, 255, 255)  # Yellow for fingertips
                radius = 6
            else:
                color = (0, 200, 100)  # Green for other landmarks
                radius = 4
            
            cv2.circle(frame, (x, y), radius, color, -1)
            cv2.circle(frame, (x, y), radius, (255, 255, 255), 1)
        
        return frame
    
    def draw_gesture_indicator(
        self,
        frame: np.ndarray,
        gesture_name: str,
        position: Tuple[int, int]
    ) -> np.ndarray:
        """Draw a gesture indicator at a position."""
        if not self.enabled:
            return frame
        
        # Draw gesture name
        text_size = cv2.getTextSize(
            gesture_name,
            self.font,
            0.7,
            2
        )[0]
        
        # Background
        cv2.rectangle(
            frame,
            (position[0] - 5, position[1] - text_size[1] - 5),
            (position[0] + text_size[0] + 5, position[1] + 5),
            (0, 0, 0),
            -1
        )
        
        # Text
        cv2.putText(
            frame,
            gesture_name,
            (position[0], position[1]),
            self.font,
            0.7,
            (0, 255, 0),
            2,
            cv2.LINE_AA
        )
        
        return frame
    
    def enable(self):
        """Enable the overlay."""
        self.enabled = True
    
    def disable(self):
        """Disable the overlay."""
        self.enabled = False
    
    def toggle(self):
        """Toggle the overlay."""
        self.enabled = not self.enabled


class FPSCounter:
    """Simple FPS counter for performance monitoring."""
    
    def __init__(self, window_size: int = 30):
        self.window_size = window_size
        self._frame_times: List[float] = []
        self._last_time = time.time()
    
    def tick(self) -> float:
        """
        Record a frame and return current FPS.
        
        Returns:
            Current FPS estimate
        """
        now = time.time()
        delta = now - self._last_time
        self._last_time = now
        
        self._frame_times.append(delta)
        
        # Keep only recent frames
        while len(self._frame_times) > self.window_size:
            self._frame_times.pop(0)
        
        # Calculate FPS
        if self._frame_times:
            avg_delta = sum(self._frame_times) / len(self._frame_times)
            return 1.0 / avg_delta if avg_delta > 0 else 0.0
        
        return 0.0
    
    def reset(self):
        """Reset the counter."""
        self._frame_times.clear()
        self._last_time = time.time()
