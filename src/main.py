#!/usr/bin/env python3
"""
TRACK - Index-Finger Gesture Mouse Controller
Main Application Entry Point

A webcam-based hand gesture mouse controller for Windows that uses 
index-finger tracking for cursor movement and hand gestures for 
desktop actions (click, drag, scroll, right-click).
"""

import sys
import time
import logging
import threading
import signal
from pathlib import Path
from typing import Optional
from dataclasses import dataclass
from enum import Enum, auto

# Add src to path for imports
src_path = Path(__file__).parent
if str(src_path) not in sys.path:
    sys.path.insert(0, str(src_path))

# Import core modules
from config import ConfigManager, Settings
from logger import setup_logging, get_logger, StateLogger
from core.camera import Camera, CameraState
from core.hand_tracker import HandTracker, HandData, TrackingState
from core.cursor_smoother import CursorSmoother, SmoothingConfig
from core.gesture_engine import GestureEngine, GestureConfig, GestureType, GestureState, GestureEvent
from core.action_controller import ActionController, ActionConfig, DragState
from core.hotkeys import HotkeyManager, PauseHandler
from ui.tray_icon import TrayIcon, AppState
from ui.debug_overlay import DebugOverlay, DebugInfo, FPSCounter

# Version guard
MIN_PYTHON_VERSION = (3, 10)
MAX_PYTHON_VERSION = (3, 12)


def check_python_version() -> bool:
    """Check if Python version is within acceptable range."""
    version = sys.version_info[:2]
    
    if version < MIN_PYTHON_VERSION:
        print(f"ERROR: Python {MIN_PYTHON_VERSION[0]}.{MIN_PYTHON_VERSION[1]} or higher is required.")
        print(f"Current version: {version[0]}.{version[1]}")
        return False
    
    if version > MAX_PYTHON_VERSION:
        print(f"WARNING: Python versions above {MAX_PYTHON_VERSION[0]}.{MAX_PYTHON_VERSION[1]} are not officially supported.")
        print(f"Current version: {version[0]}.{version[1]}")
        print("The application may not work correctly.")
    
    return True


class AppMode(Enum):
    """Application running mode."""
    NORMAL = auto()
    HEADLESS = auto()  # No tray icon
    DEBUG = auto()     # Extra debug output


@dataclass
class AppStats:
    """Application statistics."""
    start_time: float = 0.0
    frames_processed: int = 0
    hands_detected: int = 0
    gestures_detected: int = 0
    clicks_performed: int = 0
    drags_performed: int = 0
    scrolls_performed: int = 0


class TRACKApp:
    """
    Main TRACK Application.
    
    Coordinates all components:
    - Camera capture
    - Hand tracking
    - Cursor control
    - Gesture recognition
    - Mouse actions
    - System tray UI
    """
    
    def __init__(self, mode: AppMode = AppMode.NORMAL):
        self.mode = mode
        self.logger = get_logger("TRACK")
        self.state_logger = StateLogger("AppState")
        
        # Initialize logging
        setup_logging(level=logging.INFO if mode != AppMode.DEBUG else logging.DEBUG)
        self.logger.info("=" * 50)
        self.logger.info("TRACK - Hand Gesture Mouse Controller")
        self.logger.info("=" * 50)
        
        # Configuration
        self.config = ConfigManager()
        self.settings = self.config.settings
        
        # Application state
        self._running = False
        self._paused = False
        self._state = AppState.SEARCHING
        
        # Statistics
        self.stats = AppStats()
        
        # Components (initialized in _initialize)
        self.camera: Optional[Camera] = None
        self.hand_tracker: Optional[HandTracker] = None
        self.cursor_smoother: Optional[CursorSmoother] = None
        self.gesture_engine: Optional[GestureEngine] = None
        self.action_controller: Optional[ActionController] = None
        self.hotkey_manager: Optional[HotkeyManager] = None
        self.pause_handler: Optional[PauseHandler] = None
        self.tray_icon: Optional[TrayIcon] = None
        self.debug_overlay: Optional[DebugOverlay] = None
        
        # Performance tracking
        self._fps_counter = FPSCounter()
        self._last_frame_time = 0.0
        
        # Threading
        self._main_thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        
        # Register signal handlers
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
    
    def _signal_handler(self, signum, frame):
        """Handle termination signals."""
        self.logger.info(f"Received signal {signum}, shutting down...")
        self.stop()
    
    def initialize(self) -> bool:
        """
        Initialize all application components.
        
        Returns:
            True if all components initialized successfully
        """
        self.logger.info("Initializing application components...")
        
        try:
            # Initialize action controller first (safety-critical)
            self.action_controller = ActionController(ActionConfig(
                drag_hold_threshold=self.settings.drag_hold_threshold,
                right_click_hold_duration=self.settings.right_click_hold_duration,
                scroll_sensitivity=self.settings.scroll_sensitivity,
                scroll_max_speed=getattr(self.settings, 'scroll_max_speed', 50.0),
                click_cooldown=self.settings.click_cooldown
            ))
            self.logger.info("Action controller initialized")
            
            # Initialize camera
            self.camera = Camera(
                camera_index=self.settings.camera_index,
                width=self.settings.camera_width,
                height=self.settings.camera_height,
                target_fps=self.settings.target_fps
            )
            if not self.camera.initialize():
                self.logger.error("Failed to initialize camera")
                self._update_state(AppState.NO_CAMERA)
                return False
            self.logger.info("Camera initialized")
            
            # Initialize hand tracker
            self.hand_tracker = HandTracker(
                num_hands=1,
                min_confidence=0.5,
                handedness_preference=self.settings.handedness
            )
            if not self.hand_tracker.initialize():
                self.logger.error("Failed to initialize hand tracker")
                return False
            self.logger.info("Hand tracker initialized")
            
            # Initialize cursor smoother
            self.cursor_smoother = CursorSmoother(
                config=SmoothingConfig(
                    base_smoothing=self.settings.cursor_smoothing,
                    min_cutoff=1.0 - self.settings.cursor_smoothing * 0.5,
                    beta=0.007 + (1.0 - self.settings.cursor_smoothing) * 0.01,
                    d_cutoff=1.0,
                    edge_margin=self.settings.edge_slowdown_margin,
                    sensitivity=self.settings.movement_sensitivity
                )
            )
            self.logger.info("Cursor smoother initialized")
            
            # Initialize gesture engine
            self.gesture_engine = GestureEngine(GestureConfig(
                pinch_threshold=self.settings.left_click_threshold / 500.0,  # Normalize
                pinch_stability_window=self.settings.gesture_stability_window,
                double_click_window=self.settings.double_click_window,
                drag_hold_threshold=self.settings.drag_hold_threshold,
                right_click_hold_duration=self.settings.right_click_hold_duration,
                scroll_sensitivity=self.settings.scroll_sensitivity
            ))
            self.logger.info("Gesture engine initialized")
            
            # Initialize hotkey manager
            self.hotkey_manager = HotkeyManager()
            self.hotkey_manager.initialize()
            self.hotkey_manager.register(
                self.settings.pause_hotkey,
                self._toggle_pause,
                "Pause/Resume"
            )
            self.logger.info("Hotkey manager initialized")
            
            # Initialize pause handler
            self.pause_handler = PauseHandler(
                on_pause=self._on_pause,
                on_resume=self._on_resume
            )
            
            # Initialize debug overlay
            self.debug_overlay = DebugOverlay(
                enabled=self.settings.debug_overlay
            )
            self.logger.info("Debug overlay initialized")
            
            # Initialize system tray (if not headless)
            if self.mode != AppMode.HEADLESS:
                try:
                    self.tray_icon = TrayIcon(
                        on_pause_resume=self._toggle_pause,
                        on_settings=self._open_settings,
                        on_exit=self.stop
                    )
                    self.tray_icon.initialize()
                    self.logger.info("System tray initialized")
                except Exception as e:
                    self.logger.warning(f"Failed to initialize system tray: {e}")
                    self.mode = AppMode.HEADLESS
            
            self.stats.start_time = time.time()
            self._update_state(AppState.SEARCHING)
            
            self.logger.info("All components initialized successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"Initialization failed: {e}")
            return False
    
    def run(self):
        """
        Run the main application loop.
        """
        if not self.initialize():
            self.logger.error("Failed to initialize, exiting")
            return False
        
        self._running = True
        self.logger.info("Starting main loop")
        
        # Start tray icon in background
        if self.tray_icon and self.mode != AppMode.HEADLESS:
            self.tray_icon.run_detached()
        
        # Main processing loop
        try:
            while self._running:
                if not self._paused:
                    self._process_frame()
                else:
                    time.sleep(0.1)  # Sleep when paused
                    
        except KeyboardInterrupt:
            self.logger.info("Keyboard interrupt received")
        except Exception as e:
            self.logger.error(f"Main loop error: {e}")
        finally:
            self._cleanup()
        
        return True
    
    def _process_frame(self):
        """Process a single frame from the camera."""
        # Get latest frame (drop stale ones)
        frame_info = self.camera.get_latest_frame()
        
        if frame_info is None:
            time.sleep(0.001)
            return
        
        # Check for camera stall
        if self.camera.state == CameraState.STALLED:
            self._handle_camera_stall()
            return
        
        # Update FPS
        processing_fps = self._fps_counter.tick()
        self.stats.frames_processed += 1
        
        # Process hand tracking
        hand_data = self.hand_tracker.process(frame_info.frame, frame_info.timestamp)
        
        if hand_data is None:
            self._handle_tracking_loss()
            return
        
        # Hand detected
        self._update_state(AppState.ACTIVE)
        self.stats.hands_detected += 1
        
        # Get index fingertip position
        fingertip = hand_data.get_fingertip('index')
        normalized_pos = (fingertip[0], fingertip[1])
        
        # Apply smoothing and move cursor
        screen_pos = self.cursor_smoother.apply(normalized_pos, frame_info.timestamp)
        self.action_controller.move_cursor(screen_pos[0], screen_pos[1])
        
        # Process gestures
        gesture_event = self.gesture_engine.process(hand_data)
        self._handle_gesture(gesture_event, frame_info.timestamp)
        
        # Update debug info
        if self.debug_overlay.enabled:
            self._update_debug_info(hand_data, gesture_event, processing_fps)
    
    def _handle_gesture(self, event: GestureEvent, timestamp: float):
        """Handle a detected gesture event."""
        if event.gesture_type == GestureType.NONE or event.gesture_type == GestureType.CURSOR_ONLY:
            return
        
        self.stats.gestures_detected += 1
        
        if event.gesture_type == GestureType.PINCH:
            self._handle_pinch_gesture(event, timestamp)
        
        elif event.gesture_type == GestureType.THUMBS_UP:
            self._handle_thumbs_up_gesture(event, timestamp)
        
        elif event.gesture_type in (GestureType.SCROLL, GestureType.TWO_FINGER_UP, GestureType.TWO_FINGER_DOWN):
            self._handle_scroll_gesture(event, timestamp)
    
    def _handle_pinch_gesture(self, event: GestureEvent, timestamp: float):
        """Handle pinch gesture for click/drag."""
        if event.state == GestureState.DETECTED:
            # Pinch started
            self.logger.debug("Pinch detected")
        
        elif event.state == GestureState.HELD:
            # Check for drag
            if event.duration >= self.settings.drag_hold_threshold:
                if self.action_controller.drag_state == DragState.INACTIVE:
                    self.action_controller.start_drag()
                    self.stats.drags_performed += 1
                    self.logger.info("Drag started")
        
        elif event.state == GestureState.RELEASED:
            # Pinch released
            was_dragging = self.action_controller.is_dragging
            
            if was_dragging:
                self.action_controller.end_drag()
                self.logger.info("Drag ended")
            else:
                # Check for double click
                if self.gesture_engine.check_double_click(timestamp):
                    self.action_controller.double_click()
                    self.logger.info("Double click performed")
                else:
                    # Single click
                    self.action_controller.left_click()
                    self.logger.info("Left click performed")
                
                self.stats.clicks_performed += 1
                self.gesture_engine.record_action(timestamp)
    
    def _handle_thumbs_up_gesture(self, event: GestureEvent, timestamp: float):
        """Handle thumbs up gesture for right click."""
        if event.state == GestureState.HELD:
            if event.duration >= self.settings.right_click_hold_duration:
                if not self.action_controller.is_in_cooldown():
                    self.action_controller.right_click()
                    self.stats.clicks_performed += 1
                    self.gesture_engine.record_action(timestamp)
                    self.logger.info("Right click performed")
    
    def _handle_scroll_gesture(self, event: GestureEvent, timestamp: float):
        """Handle scroll gesture."""
        if event.state == GestureState.HELD:
            delta_y = event.delta[1]
            velocity = event.velocity
            
            if abs(delta_y) > 0.001:  # Minimum threshold
                self.action_controller.scroll(delta_y, velocity)
                self.stats.scrolls_performed += 1
    
    def _handle_tracking_loss(self):
        """Handle loss of hand tracking."""
        if self._state != AppState.SEARCHING:
            self._update_state(AppState.SEARCHING)
            self.state_logger.log_transition("SEARCHING", "Hand lost")
            
            # Reset gesture engine
            self.gesture_engine.reset()
            
            # CRITICAL: Force release any mouse buttons
            self.action_controller.handle_tracking_loss()
            
            # Reset cursor smoother
            self.cursor_smoother.reset()
    
    def _handle_camera_stall(self):
        """Handle camera stall/failure."""
        self._update_state(AppState.STALLED)
        self.state_logger.log_transition("STALLED", "Camera stalled")
        
        # Force release any mouse buttons
        self.action_controller.handle_tracking_loss()
        
        # Try to restart camera
        self.logger.info("Attempting camera restart...")
        time.sleep(1.0)
        
        if self.camera.restart():
            self._update_state(AppState.SEARCHING)
            self.logger.info("Camera restarted successfully")
        else:
            self._update_state(AppState.NO_CAMERA)
            self.logger.error("Camera restart failed")
    
    def _update_state(self, state: AppState, tooltip: str = None):
        """Update application state and tray icon."""
        self._state = state
        
        if self.tray_icon:
            self.tray_icon.update_state(state, tooltip)
    
    def _update_debug_info(self, hand_data: HandData, event: GestureEvent, fps: float):
        """Update debug overlay information."""
        info = DebugInfo(
            camera_fps=self.camera.fps,
            processing_fps=fps,
            tracking_state=self._state.name,
            hand_detected=True,
            confidence=hand_data.confidence,
            current_gesture=event.gesture_type.name,
            gesture_state=event.state.name,
            gesture_duration=event.duration,
            left_button=self.action_controller.left_button_state.name,
            right_button=self.action_controller.right_button_state.name,
            drag_state=self.action_controller.drag_state.name,
            scroll_active=event.gesture_type in (GestureType.SCROLL, GestureType.TWO_FINGER_UP, GestureType.TWO_FINGER_DOWN),
            scroll_direction="" if event.delta[1] == 0 else ("UP" if event.delta[1] < 0 else "DOWN"),
            smoothing_strength=self.cursor_smoother.smoothing_strength,
            cursor_velocity=self.cursor_smoother.velocity,
            cursor_position=self.action_controller.get_cursor_pos(),
            hand_position=hand_data.get_fingertip('index')[:2]
        )
        
        # Store for potential overlay rendering
        self._debug_info = info
    
    def _toggle_pause(self):
        """Toggle pause state."""
        self._paused = not self._paused
        
        if self._paused:
            self._on_pause()
        else:
            self._on_resume()
    
    def _on_pause(self):
        """Handle pause event."""
        self.logger.info("Application paused")
        self._update_state(AppState.PAUSED)
        
        # Reset all gesture states
        self.gesture_engine.reset()
        
        # Force release any mouse buttons
        self.action_controller.handle_tracking_loss()
    
    def _on_resume(self):
        """Handle resume event."""
        self.logger.info("Application resumed")
        self._update_state(AppState.SEARCHING)
        
        # Reset cursor smoother
        self.cursor_smoother.reset()
    
    def _open_settings(self):
        """Open settings window."""
        try:
            from ui.settings_window import SettingsWindow
            
            def on_save():
                # Reload settings
                self._apply_settings()
            
            settings_window = SettingsWindow(self.config, on_save)
            settings_window.show()
            
        except Exception as e:
            self.logger.error(f"Failed to open settings: {e}")
    
    def _apply_settings(self):
        """Apply updated settings."""
        self.settings = self.config.settings
        
        # Update cursor smoother
        self.cursor_smoother.update_config(SmoothingConfig(
            base_smoothing=self.settings.cursor_smoothing,
            min_cutoff=1.0 - self.settings.cursor_smoothing * 0.5,
            beta=0.007 + (1.0 - self.settings.cursor_smoothing) * 0.01,
            edge_margin=self.settings.edge_slowdown_margin,
            sensitivity=self.settings.movement_sensitivity
        ))
        
        # Update debug overlay
        self.debug_overlay.enabled = self.settings.debug_overlay
        
        self.logger.info("Settings applied")
    
    def stop(self):
        """Stop the application."""
        self.logger.info("Stopping application...")
        self._running = False
    
    def _cleanup(self):
        """Clean up all resources."""
        self.logger.info("Cleaning up resources...")
        
        # Force release any mouse buttons (CRITICAL)
        if self.action_controller:
            self.action_controller.reset()
        
        # Dispose components in reverse order
        if self.tray_icon:
            self.tray_icon.stop()
        
        if self.hotkey_manager:
            self.hotkey_manager.dispose()
        
        if self.hand_tracker:
            self.hand_tracker.dispose()
        
        if self.camera:
            self.camera.dispose()
        
        # Log final statistics
        elapsed = time.time() - self.stats.start_time
        self.logger.info(f"Session statistics:")
        self.logger.info(f"  Duration: {elapsed:.1f} seconds")
        self.logger.info(f"  Frames processed: {self.stats.frames_processed}")
        self.logger.info(f"  Hands detected: {self.stats.hands_detected}")
        self.logger.info(f"  Gestures detected: {self.stats.gestures_detected}")
        self.logger.info(f"  Clicks performed: {self.stats.clicks_performed}")
        self.logger.info(f"  Drags performed: {self.stats.drags_performed}")
        self.logger.info(f"  Scrolls performed: {self.stats.scrolls_performed}")
        
        self.logger.info("TRACK shutdown complete")


def main():
    """Main entry point."""
    # Check Python version
    if not check_python_version():
        sys.exit(1)
    
    # Parse command line arguments
    mode = AppMode.NORMAL
    
    if "--headless" in sys.argv:
        mode = AppMode.HEADLESS
    elif "--debug" in sys.argv:
        mode = AppMode.DEBUG
    
    # Create and run application
    app = TRACKApp(mode=mode)
    
    try:
        success = app.run()
        sys.exit(0 if success else 1)
    except Exception as e:
        logging.error(f"Fatal error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
