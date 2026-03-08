"""
Hand Tracking Module for TRACK
Uses MediaPipe Tasks API for hand landmark detection.
"""

import numpy as np
import logging
import time
from typing import Optional, List, Tuple
from dataclasses import dataclass
from enum import Enum, auto

try:
    import mediapipe as mp
    from mediapipe.tasks import python
    from mediapipe.tasks.python import vision
    MEDIAPIPE_AVAILABLE = True
except ImportError:
    MEDIAPIPE_AVAILABLE = False

logger = logging.getLogger(__name__)


class HandLandmark:
    """Hand landmark indices matching MediaPipe."""
    WRIST = 0
    THUMB_CMC = 1
    THUMB_MCP = 2
    THUMB_IP = 3
    THUMB_TIP = 4
    INDEX_MCP = 5
    INDEX_PIP = 6
    INDEX_DIP = 7
    INDEX_TIP = 8
    MIDDLE_MCP = 9
    MIDDLE_PIP = 10
    MIDDLE_DIP = 11
    MIDDLE_TIP = 12
    RING_MCP = 13
    RING_PIP = 14
    RING_DIP = 15
    RING_TIP = 16
    PINKY_MCP = 17
    PINKY_PIP = 18
    PINKY_DIP = 19
    PINKY_TIP = 20


class TrackingState(Enum):
    """Tracking state enumeration."""
    NO_HAND = auto()
    SEARCHING = auto()
    ACTIVE = auto()
    REACQUIRING = auto()
    STALLED = auto()


@dataclass
class HandData:
    """Data structure for detected hand information."""
    landmarks: np.ndarray  # 21 x 3 array (x, y, z)
    handedness: str  # "Left" or "Right"
    confidence: float
    timestamp: float
    
    def get_landmark(self, index: int) -> Tuple[float, float, float]:
        """Get a specific landmark position."""
        return tuple(self.landmarks[index])
    
    def get_fingertip(self, finger: str) -> Tuple[float, float, float]:
        """Get fingertip position for a specific finger."""
        finger_tips = {
            'thumb': HandLandmark.THUMB_TIP,
            'index': HandLandmark.INDEX_TIP,
            'middle': HandLandmark.MIDDLE_TIP,
            'ring': HandLandmark.RING_TIP,
            'pinky': HandLandmark.PINKY_TIP
        }
        return self.get_landmark(finger_tips[finger])
    
    def get_finger_mcp(self, finger: str) -> Tuple[float, float, float]:
        """Get MCP (knuckle) position for a specific finger."""
        finger_mcps = {
            'thumb': HandLandmark.THUMB_MCP,
            'index': HandLandmark.INDEX_MCP,
            'middle': HandLandmark.MIDDLE_MCP,
            'ring': HandLandmark.RING_MCP,
            'pinky': HandLandmark.PINKY_MCP
        }
        return self.get_landmark(finger_mcps[finger])


class HandTracker:
    """
    Hand tracking using MediaPipe Tasks API.
    Detects hand landmarks for gesture recognition.
    """
    
    def __init__(
        self,
        model_path: str = "hand_landmarker.task",
        num_hands: int = 1,
        min_confidence: float = 0.5,
        handedness_preference: str = "right"
    ):
        if not MEDIAPIPE_AVAILABLE:
            raise ImportError("MediaPipe is not installed. Install with: pip install mediapipe")
        
        self.num_hands = num_hands
        self.min_confidence = min_confidence
        self.handedness_preference = handedness_preference
        
        self._detector: Optional[vision.HandLandmarker] = None
        self._state = TrackingState.NO_HAND
        self._last_detection_time: float = 0
        self._detection_count: int = 0
        
        # Model path handling
        self._model_path = self._find_model(model_path)
    
    def _find_model(self, model_path: str) -> str:
        """Find the hand landmark model file."""
        import os
        from pathlib import Path
        
        # Check common locations
        search_paths = [
            Path(model_path),
            Path(__file__).parent.parent.parent / "assets" / model_path,
            Path(__file__).parent.parent / "assets" / model_path,
            Path.cwd() / model_path,
        ]
        
        # Also check in executable directory for packaged apps
        if hasattr(sys, '_MEIPASS'):
            search_paths.insert(0, Path(sys._MEIPASS) / "assets" / model_path)
        
        import sys
        for path in search_paths:
            if path.exists():
                logger.info(f"Found hand model at: {path}")
                return str(path)
        
        # Model not found - will need to download
        logger.warning(f"Hand model not found. Will download to: {search_paths[1]}")
        return self._download_model(str(search_paths[1]))
    
    def _download_model(self, target_path: str) -> str:
        """Download the hand landmark model."""
        import urllib.request
        import os
        
        model_url = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"
        
        os.makedirs(os.path.dirname(target_path), exist_ok=True)
        
        logger.info("Downloading hand landmark model...")
        try:
            urllib.request.urlretrieve(model_url, target_path)
            logger.info(f"Model downloaded to: {target_path}")
            return target_path
        except Exception as e:
            logger.error(f"Failed to download model: {e}")
            raise
    
    def initialize(self) -> bool:
        """
        Initialize the hand tracker.
        
        Returns:
            True if successful, False otherwise
        """
        try:
            # Create hand landmarker options
            base_options = python.BaseOptions(model_asset_path=self._model_path)
            
            options = vision.HandLandmarkerOptions(
                base_options=base_options,
                num_hands=self.num_hands,
                min_hand_detection_confidence=self.min_confidence,
                min_hand_presence_confidence=self.min_confidence,
                min_tracking_confidence=self.min_confidence
            )
            
            self._detector = vision.HandLandmarker.create_from_options(options)
            logger.info("Hand tracker initialized successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to initialize hand tracker: {e}")
            return False
    
    def process(self, frame: np.ndarray, timestamp: float = None) -> Optional[HandData]:
        """
        Process a frame and detect hand landmarks.
        
        Args:
            frame: RGB image as numpy array
            timestamp: Optional timestamp for the frame
        
        Returns:
            HandData if hand detected, None otherwise
        """
        if self._detector is None:
            logger.warning("Hand tracker not initialized")
            return None
        
        if timestamp is None:
            timestamp = time.time()
        
        try:
            # Convert to MediaPipe image format
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame)
            
            # Detect hands
            detection_result = self._detector.detect(mp_image)
            
            if not detection_result.hand_landmarks:
                self._state = TrackingState.SEARCHING
                return None
            
            # Get the preferred hand or first detected
            selected_idx = 0
            for idx, handedness in enumerate(detection_result.handedness):
                if len(detection_result.handedness) > 1:
                    # Multiple hands - prefer specified handedness
                    hand_label = handedness[0].category_name
                    # Note: MediaPipe returns mirrored handedness
                    expected = "Right" if self.handedness_preference == "left" else "Left"
                    if hand_label == expected:
                        selected_idx = idx
                        break
            
            # Extract landmarks
            landmarks = detection_result.hand_landmarks[selected_idx]
            handedness = detection_result.handedness[selected_idx][0]
            
            # Convert to numpy array (normalized coordinates)
            landmark_array = np.array([
                [lm.x, lm.y, lm.z] for lm in landmarks
            ])
            
            # Adjust handedness for mirror effect
            raw_handedness = handedness.category_name
            adjusted_handedness = "Right" if raw_handedness == "Left" else "Left"
            
            self._state = TrackingState.ACTIVE
            self._last_detection_time = timestamp
            self._detection_count += 1
            
            return HandData(
                landmarks=landmark_array,
                handedness=adjusted_handedness,
                confidence=handedness.score,
                timestamp=timestamp
            )
            
        except Exception as e:
            logger.error(f"Hand detection error: {e}")
            self._state = TrackingState.STALLED
            return None
    
    @property
    def state(self) -> TrackingState:
        """Get current tracking state."""
        return self._state
    
    def get_state_info(self) -> Tuple[TrackingState, int]:
        """Get tracking state information."""
        return self._state, self._detection_count
    
    def dispose(self):
        """Release resources."""
        if self._detector is not None:
            self._detector.close()
            self._detector = None
        logger.info("Hand tracker disposed")


def calculate_distance(point1: Tuple[float, float], point2: Tuple[float, float]) -> float:
    """Calculate Euclidean distance between two 2D points."""
    return np.sqrt((point1[0] - point2[0])**2 + (point1[1] - point2[1])**2)


def calculate_3d_distance(point1: Tuple[float, float, float], point2: Tuple[float, float, float]) -> float:
    """Calculate Euclidean distance between two 3D points."""
    return np.sqrt(
        (point1[0] - point2[0])**2 + 
        (point1[1] - point2[1])**2 + 
        (point1[2] - point2[2])**2
    )


def is_finger_extended(hand_data: HandData, finger: str) -> bool:
    """
    Determine if a finger is extended.
    
    Args:
        hand_data: Hand landmark data
        finger: Finger name ('thumb', 'index', 'middle', 'ring', 'pinky')
    
    Returns:
        True if finger is extended, False otherwise
    """
    finger_indices = {
        'thumb': (HandLandmark.THUMB_TIP, HandLandmark.THUMB_IP, HandLandmark.THUMB_MCP),
        'index': (HandLandmark.INDEX_TIP, HandLandmark.INDEX_PIP, HandLandmark.INDEX_MCP),
        'middle': (HandLandmark.MIDDLE_TIP, HandLandmark.MIDDLE_PIP, HandLandmark.MIDDLE_MCP),
        'ring': (HandLandmark.RING_TIP, HandLandmark.RING_PIP, HandLandmark.RING_MCP),
        'pinky': (HandLandmark.PINKY_TIP, HandLandmark.PINKY_PIP, HandLandmark.PINKY_MCP)
    }
    
    tip_idx, pip_idx, mcp_idx = finger_indices[finger]
    
    tip = hand_data.get_landmark(tip_idx)
    pip = hand_data.get_landmark(pip_idx)
    mcp = hand_data.get_landmark(mcp_idx)
    
    if finger == 'thumb':
        # For thumb, check if tip is farther from wrist than IP joint
        wrist = hand_data.get_landmark(HandLandmark.WRIST)
        tip_dist = calculate_3d_distance(tip, wrist)
        ip_dist = calculate_3d_distance(pip, wrist)
        return tip_dist > ip_dist
    else:
        # For other fingers, tip should be above PIP in y direction
        # (lower y value means higher on screen)
        return tip[1] < pip[1]
