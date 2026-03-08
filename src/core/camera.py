"""
Camera Handling Module for TRACK
Manages webcam capture with real-time frame processing and frame dropping.
"""

import cv2
import numpy as np
import threading
import time
import logging
from typing import Optional, Tuple, Callable
from dataclasses import dataclass
from enum import Enum, auto

logger = logging.getLogger(__name__)


class CameraState(Enum):
    """Camera state enumeration."""
    UNINITIALIZED = auto()
    INITIALIZING = auto()
    ACTIVE = auto()
    STALLED = auto()
    NO_CAMERA = auto()
    DISPOSED = auto()


@dataclass
class FrameInfo:
    """Information about a captured frame."""
    frame: np.ndarray
    timestamp: float
    frame_number: int


class Camera:
    """
    Camera handler with real-time frame capture.
    Drops stale frames to maintain real-time responsiveness.
    """
    
    def __init__(
        self,
        camera_index: int = 0,
        width: int = 640,
        height: int = 480,
        target_fps: int = 30
    ):
        self.camera_index = camera_index
        self.width = width
        self.height = height
        self.target_fps = target_fps
        self.frame_time = 1.0 / target_fps
        
        self._cap: Optional[cv2.VideoCapture] = None
        self._state = CameraState.UNINITIALIZED
        self._latest_frame: Optional[FrameInfo] = None
        self._frame_number = 0
        self._lock = threading.Lock()
        self._capture_thread: Optional[threading.Thread] = None
        self._running = False
        
        # FPS tracking
        self._fps_samples: list = []
        self._last_fps_update = time.time()
        self._current_fps = 0.0
    
    @property
    def state(self) -> CameraState:
        """Get current camera state."""
        return self._state
    
    @property
    def fps(self) -> float:
        """Get current frames per second."""
        return self._current_fps
    
    def initialize(self) -> bool:
        """
        Initialize the camera.
        
        Returns:
            True if successful, False otherwise
        """
        if self._state in (CameraState.ACTIVE, CameraState.INITIALIZING):
            return True
        
        self._state = CameraState.INITIALIZING
        logger.info(f"Initializing camera {self.camera_index}...")
        
        try:
            # Try DirectShow first on Windows for better performance
            if hasattr(cv2, 'CAP_DSHOW'):
                self._cap = cv2.VideoCapture(self.camera_index, cv2.CAP_DSHOW)
            else:
                self._cap = cv2.VideoCapture(self.camera_index)
            
            if not self._cap.isOpened():
                logger.error(f"Failed to open camera {self.camera_index}")
                self._state = CameraState.NO_CAMERA
                return False
            
            # Set camera properties
            self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
            self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
            self._cap.set(cv2.CAP_PROP_FPS, self.target_fps)
            self._cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # Minimize buffer to reduce latency
            
            # Verify actual resolution
            actual_width = int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            actual_height = int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            actual_fps = self._cap.get(cv2.CAP_PROP_FPS)
            
            logger.info(f"Camera opened: {actual_width}x{actual_height} @ {actual_fps:.1f} FPS")
            
            # Start capture thread
            self._running = True
            self._capture_thread = threading.Thread(target=self._capture_loop, daemon=True)
            self._capture_thread.start()
            
            # Wait for first frame
            timeout = time.time() + 5.0
            while time.time() < timeout and self._latest_frame is None:
                time.sleep(0.01)
            
            if self._latest_frame is not None:
                self._state = CameraState.ACTIVE
                logger.info("Camera initialized successfully")
                return True
            else:
                logger.error("Camera failed to produce frames")
                self._state = CameraState.STALLED
                return False
                
        except Exception as e:
            logger.error(f"Camera initialization failed: {e}")
            self._state = CameraState.NO_CAMERA
            return False
    
    def _capture_loop(self):
        """Background thread for continuous frame capture."""
        consecutive_failures = 0
        max_failures = 30  # Allow up to 30 consecutive failures before giving up
        
        while self._running and self._cap is not None:
            try:
                # Read frame (non-blocking due to buffer size = 1)
                ret, frame = self._cap.read()
                
                if ret and frame is not None:
                    consecutive_failures = 0
                    
                    # Convert to RGB for MediaPipe
                    frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    
                    with self._lock:
                        self._frame_number += 1
                        self._latest_frame = FrameInfo(
                            frame=frame_rgb,
                            timestamp=time.time(),
                            frame_number=self._frame_number
                        )
                    
                    # Update FPS calculation
                    self._update_fps()
                else:
                    consecutive_failures += 1
                    if consecutive_failures >= max_failures:
                        logger.error(f"Camera stalled: {consecutive_failures} consecutive failures")
                        self._state = CameraState.STALLED
                        break
                    time.sleep(0.001)  # Brief sleep on failure
                    
            except Exception as e:
                logger.error(f"Frame capture error: {e}")
                consecutive_failures += 1
                if consecutive_failures >= max_failures:
                    self._state = CameraState.STALLED
                    break
        
        logger.debug("Capture thread exiting")
    
    def _update_fps(self):
        """Update FPS calculation."""
        now = time.time()
        self._fps_samples.append(now)
        
        # Keep only samples from last second
        self._fps_samples = [t for t in self._fps_samples if now - t < 1.0]
        
        # Update FPS every 0.5 seconds
        if now - self._last_fps_update >= 0.5:
            self._current_fps = len(self._fps_samples)
            self._last_fps_update = now
    
    def get_latest_frame(self) -> Optional[FrameInfo]:
        """
        Get the latest frame, dropping any stale ones.
        
        Returns:
            FrameInfo with the latest frame, or None if unavailable
        """
        with self._lock:
            return self._latest_frame
    
    def get_state_info(self) -> Tuple[CameraState, float, int]:
        """
        Get camera state information.
        
        Returns:
            Tuple of (state, fps, frame_count)
        """
        return self._state, self._current_fps, self._frame_number
    
    def is_active(self) -> bool:
        """Check if camera is active and producing frames."""
        return self._state == CameraState.ACTIVE
    
    def restart(self) -> bool:
        """Restart the camera after a failure."""
        logger.info("Restarting camera...")
        self.dispose()
        time.sleep(0.5)  # Brief pause before restart
        return self.initialize()
    
    def dispose(self):
        """Release camera resources."""
        self._running = False
        
        if self._capture_thread is not None and self._capture_thread.is_alive():
            self._capture_thread.join(timeout=1.0)
        
        if self._cap is not None:
            self._cap.release()
            self._cap = None
        
        self._latest_frame = None
        self._state = CameraState.DISPOSED
        logger.info("Camera disposed")


def list_available_cameras(max_test: int = 5) -> list:
    """
    List available camera devices.
    
    Args:
        max_test: Maximum number of camera indices to test
    
    Returns:
        List of working camera indices
    """
    available = []
    
    for i in range(max_test):
        if hasattr(cv2, 'CAP_DSHOW'):
            cap = cv2.VideoCapture(i, cv2.CAP_DSHOW)
        else:
            cap = cv2.VideoCapture(i)
        
        if cap.isOpened():
            available.append(i)
            cap.release()
    
    logger.info(f"Available cameras: {available}")
    return available
