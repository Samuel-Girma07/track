# TRACK - Hand Gesture Mouse Controller

A webcam-based hand gesture mouse controller for Windows that uses index-finger tracking for cursor movement and hand gestures for desktop actions.

## Features

- **Cursor Movement**: Smooth, responsive cursor control using your index fingertip
- **Left Click**: Thumb + Middle-finger pinch gesture
- **Double Click**: Two quick pinches in succession
- **Drag**: Pinch and hold for dragging objects
- **Right Click**: Thumbs-up gesture held for ~400ms
- **Scroll**: Two-finger (Index + Middle) vertical gesture
- **Pause/Resume**: F4 hotkey or system tray menu

## Requirements

- **OS**: Windows 11 (Windows 10 may work)
- **Python**: 3.10 - 3.12
- **Hardware**: Standard webcam (640x480 or higher, 30 FPS recommended)

## Installation

### From Source

1. **Clone or download** this repository

2. **Create a virtual environment** (recommended):
   ```bash
   python -m venv venv
   venv\Scripts\activate
   ```

3. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Run the application**:
   ```bash
   python src\main.py
   ```
   
   Or use the launcher:
   ```bash
   launch.bat
   ```

### Standalone Executable

1. **Build the executable**:
   ```bash
   build.bat
   ```

2. The executable will be created in `dist\TRACK.exe`

## Usage

### Gesture Guide

| Action | Gesture | Notes |
|--------|---------|-------|
| **Cursor Movement** | Point with index finger | Only index fingertip moves cursor |
| **Left Click** | Pinch thumb + middle finger | Quick pinch and release |
| **Double Click** | Two quick pinches | Within ~500ms |
| **Drag** | Pinch and hold | Hold for ~300ms to start drag |
| **Right Click** | Thumbs up gesture | Hold for ~400ms |
| **Scroll Up** | Two fingers up | Index + middle pointing up, move up |
| **Scroll Down** | Two fingers down | Index + middle pointing up, move down |

### Controls

- **F4**: Pause/Resume tracking
- **System Tray**: Right-click for menu (Pause, Settings, Exit)

### Tips for Best Results

1. **Lighting**: Ensure good lighting on your hand
2. **Background**: Use a plain, contrasting background
3. **Distance**: Keep your hand 30-60cm from the camera
4. **Steady**: Hold gestures briefly to ensure detection
5. **Hand**: Use your dominant hand (configurable in settings)

## Configuration

Settings are saved to `%LOCALAPPDATA%\TRACK\settings.json` and persist across runs.

### Available Settings

- **Cursor Smoothing**: 0 (responsive) to 1 (stable)
- **Movement Sensitivity**: 0.5x to 2.0x
- **Edge Slowdown Margin**: Pixels from edge for slowdown
- **Left Click Threshold**: Pinch detection distance
- **Drag Hold Threshold**: Milliseconds before drag activates
- **Double-Click Window**: Milliseconds for double-click detection
- **Right-Click Hold Duration**: Milliseconds for right-click
- **Scroll Sensitivity**: Scroll speed multiplier
- **Handedness**: Left or Right hand preference
- **Debug Overlay**: Show on-screen debug information

## Troubleshooting

### Camera Not Detected
- Ensure no other application is using the camera
- Try changing the Camera Index in Settings (try 0, 1, 2, etc.)

### Cursor Jitters
- Increase Cursor Smoothing
- Improve lighting conditions
- Keep hand steady

### Gestures Not Detected
- Improve lighting
- Use a contrasting background
- Make gestures more pronounced
- Adjust gesture thresholds in Settings

### Accidental Clicks
- Increase Click Cooldown
- Increase Drag Hold Threshold
- Increase Left Click Threshold

### Scroll Not Working
- Ensure both index and middle fingers are extended
- Ring and pinky fingers should be closed
- Try adjusting Scroll Sensitivity

## Architecture

```
src/
├── main.py                    # Application entry point
├── config.py                  # Configuration management
├── logger.py                  # Logging system
├── core/
│   ├── camera.py              # Camera handling
│   ├── hand_tracker.py        # MediaPipe hand tracking
│   ├── cursor_smoother.py     # Adaptive cursor smoothing
│   ├── gesture_engine.py      # Gesture recognition
│   ├── action_controller.py   # Mouse actions
│   └── hotkeys.py             # Hotkey support
└── ui/
    ├── tray_icon.py           # System tray
    ├── debug_overlay.py       # Debug display
    └── settings_window.py     # Settings GUI
```

## Development

### Debug Mode

Run with debug output:
```bash
python src\main.py --debug
```

### Headless Mode

Run without system tray (useful for debugging):
```bash
python src\main.py --headless
```

## License

This project is provided as-is for educational and personal use.

## Acknowledgments

- [MediaPipe](https://mediapipe.dev/) for hand tracking
- OpenCV for image processing
- PyStray for system tray integration
