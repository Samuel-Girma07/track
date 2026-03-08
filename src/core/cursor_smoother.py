"""
Cursor Smoothing Module for TRACK
Implements adaptive smoothing for stable yet responsive cursor movement.
"""

import numpy as np
import time
import logging
from typing import Tuple, Optional
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class SmoothingConfig:
    """Configuration for the cursor smoother."""
    # Base smoothing factor (0.0 = no smoothing, 1.0 = max smoothing)
    base_smoothing: float = 0.3
    
    # Minimum cutoff frequency for One-Euro filter
    min_cutoff: float = 1.0
    
    # Speed coefficient (higher = more responsive when moving fast)
    beta: float = 0.007
    
    # Derivative cutoff frequency
    d_cutoff: float = 1.0
    
    # Edge slowdown margin in pixels
    edge_margin: int = 50
    
    # Sensitivity multiplier
    sensitivity: float = 1.0


class OneEuroFilter:
    """
    One Euro Filter implementation for low-latency smoothing.
    
    This filter provides adaptive smoothing that is:
    - Stable when the cursor is nearly still
    - Responsive when the cursor is moving quickly
    """
    
    def __init__(self, min_cutoff: float = 1.0, beta: float = 0.007, d_cutoff: float = 1.0):
        self.min_cutoff = min_cutoff
        self.beta = beta
        self.d_cutoff = d_cutoff
        
        self._x_prev: Optional[np.ndarray] = None
        self._dx_prev: Optional[np.ndarray] = None
        self._t_prev: Optional[float] = None
    
    def _alpha(self, cutoff: float, te: float) -> float:
        """Calculate the smoothing factor alpha."""
        r = 2 * np.pi * cutoff * te
        return r / (r + 1)
    
    def filter(self, x: np.ndarray, timestamp: float = None) -> np.ndarray:
        """
        Apply the One Euro filter to the input.
        
        Args:
            x: Input value (can be scalar or array)
            timestamp: Current timestamp (uses time.time() if None)
        
        Returns:
            Filtered value
        """
        if timestamp is None:
            timestamp = time.time()
        
        x = np.asarray(x, dtype=np.float64)
        
        # First call - no filtering
        if self._x_prev is None:
            self._x_prev = x
            self._dx_prev = np.zeros_like(x)
            self._t_prev = timestamp
            return x
        
        # Calculate time elapsed
        te = timestamp - self._t_prev
        if te <= 0:
            return self._x_prev
        
        # Calculate derivative
        dx = (x - self._x_prev) / te
        
        # Filter derivative
        alpha_d = self._alpha(self.d_cutoff, te)
        dx_hat = alpha_d * dx + (1 - alpha_d) * self._dx_prev
        
        # Calculate speed (magnitude of derivative)
        speed = np.linalg.norm(dx_hat)
        
        # Adaptive cutoff based on speed
        cutoff = self.min_cutoff + self.beta * speed
        
        # Filter value
        alpha = self._alpha(cutoff, te)
        x_hat = alpha * x + (1 - alpha) * self._x_prev
        
        # Update state
        self._x_prev = x_hat
        self._dx_prev = dx_hat
        self._t_prev = timestamp
        
        return x_hat
    
    def reset(self):
        """Reset the filter state."""
        self._x_prev = None
        self._dx_prev = None
        self._t_prev = None


class CursorSmoother:
    """
    High-level cursor smoothing with multiple filtering strategies.
    Combines One-Euro filter with edge slowdown and sensitivity scaling.
    """
    
    def __init__(self, config: SmoothingConfig = None, screen_size: Tuple[int, int] = None):
        self.config = config or SmoothingConfig()
        
        # Get screen size
        if screen_size is None:
            try:
                import ctypes
                user32 = ctypes.windll.user32
                self.screen_width = user32.GetSystemMetrics(0)
                self.screen_height = user32.GetSystemMetrics(1)
            except Exception:
                self.screen_width = 1920
                self.screen_height = 1080
        else:
            self.screen_width, self.screen_height = screen_size
        
        # Create filters for x and y
        self._filter_x = OneEuroFilter(
            min_cutoff=self.config.min_cutoff,
            beta=self.config.beta,
            d_cutoff=self.config.d_cutoff
        )
        self._filter_y = OneEuroFilter(
            min_cutoff=self.config.min_cutoff,
            beta=self.config.beta,
            d_cutoff=self.config.d_cutoff
        )
        
        # Tracking
        self._last_raw_pos: Optional[Tuple[int, int]] = None
        self._last_smooth_pos: Optional[Tuple[int, int]] = None
        self._last_timestamp: float = 0
        self._velocity: float = 0.0
    
    def apply(
        self,
        normalized_pos: Tuple[float, float],
        timestamp: float = None
    ) -> Tuple[int, int]:
        """
        Apply smoothing and transform to screen coordinates.
        
        Args:
            normalized_pos: Normalized position (0-1, 0-1) from hand tracking
            timestamp: Optional timestamp for filter
        
        Returns:
            Smoothed screen coordinates (x, y)
        """
        if timestamp is None:
            timestamp = time.time()
        
        # Apply sensitivity scaling
        x_norm = normalized_pos[0] * self.config.sensitivity
        y_norm = normalized_pos[1] * self.config.sensitivity
        
        # Clamp to valid range
        x_norm = max(0.0, min(1.0, x_norm))
        y_norm = max(0.0, min(1.0, y_norm))
        
        # Convert to screen coordinates
        raw_x = x_norm * self.screen_width
        raw_y = y_norm * self.screen_height
        
        # Apply One-Euro filter
        smooth_x = self._filter_x.filter(np.array([raw_x]), timestamp)[0]
        smooth_y = self._filter_y.filter(np.array([raw_y]), timestamp)[0]
        
        # Apply edge slowdown
        smooth_x, smooth_y = self._apply_edge_slowdown(smooth_x, smooth_y)
        
        # Convert to integers
        result_x = int(round(smooth_x))
        result_y = int(round(smooth_y))
        
        # Ensure within screen bounds
        result_x = max(0, min(self.screen_width - 1, result_x))
        result_y = max(0, min(self.screen_height - 1, result_y))
        
        # Update tracking
        if self._last_raw_pos is not None:
            dx = result_x - self._last_smooth_pos[0]
            dy = result_y - self._last_smooth_pos[1]
            self._velocity = np.sqrt(dx**2 + dy**2)
        
        self._last_raw_pos = (int(raw_x), int(raw_y))
        self._last_smooth_pos = (result_x, result_y)
        self._last_timestamp = timestamp
        
        return result_x, result_y
    
    def _apply_edge_slowdown(self, x: float, y: float) -> Tuple[float, float]:
        """Apply slowdown near screen edges."""
        margin = self.config.edge_margin
        
        if margin <= 0:
            return x, y
        
        # Calculate slowdown factors
        slowdown_x = 1.0
        slowdown_y = 1.0
        
        # Left edge
        if x < margin:
            slowdown_x = x / margin
        # Right edge
        elif x > self.screen_width - margin:
            slowdown_x = (self.screen_width - x) / margin
        
        # Top edge
        if y < margin:
            slowdown_y = y / margin
        # Bottom edge
        elif y > self.screen_height - margin:
            slowdown_y = (self.screen_height - y) / margin
        
        # Apply quadratic slowdown for smoother feel
        slowdown_factor = min(slowdown_x, slowdown_y)
        slowdown_factor = slowdown_factor ** 0.5  # Square root for gentler slowdown
        
        # Blend towards edge position
        if slowdown_factor < 1.0:
            if self._last_smooth_pos is not None:
                last_x, last_y = self._last_smooth_pos
                x = last_x + (x - last_x) * slowdown_factor
                y = last_y + (y - last_y) * slowdown_factor
        
        return x, y
    
    @property
    def velocity(self) -> float:
        """Get current cursor velocity."""
        return self._velocity
    
    @property
    def smoothing_strength(self) -> float:
        """
        Get current smoothing strength indicator.
        Higher values mean more smoothing is being applied.
        """
        # Based on velocity - more smoothing when still
        if self._velocity < 5:
            return 0.8
        elif self._velocity < 20:
            return 0.5
        else:
            return 0.2
    
    def reset(self):
        """Reset the smoother state."""
        self._filter_x.reset()
        self._filter_y.reset()
        self._last_raw_pos = None
        self._last_smooth_pos = None
        self._last_timestamp = 0
        self._velocity = 0.0
    
    def update_config(self, config: SmoothingConfig):
        """Update smoother configuration."""
        self.config = config
        self._filter_x = OneEuroFilter(
            min_cutoff=config.min_cutoff,
            beta=config.beta,
            d_cutoff=config.d_cutoff
        )
        self._filter_y = OneEuroFilter(
            min_cutoff=config.min_cutoff,
            beta=config.beta,
            d_cutoff=config.d_cutoff
        )
    
    def get_screen_size(self) -> Tuple[int, int]:
        """Get the current screen size."""
        return self.screen_width, self.screen_height
