"""
Settings Window for TRACK
Provides a GUI for configuring application settings.
"""

import logging
import threading
from typing import Callable, Optional

logger = logging.getLogger(__name__)

# Try to import tkinter
try:
    import tkinter as tk
    from tkinter import ttk, messagebox
    TKINTER_AVAILABLE = True
except ImportError:
    TKINTER_AVAILABLE = False
    logger.warning("tkinter not available. Settings window disabled.")


class SettingsWindow:
    """
    Settings window for configuring TRACK.
    """
    
    def __init__(self, config_manager, on_save: Callable = None):
        if not TKINTER_AVAILABLE:
            raise ImportError("tkinter is required for settings window")
        
        self._config_manager = config_manager
        self._on_save = on_save
        self._window: Optional[tk.Tk] = None
        self._widgets = {}
    
    def show(self):
        """Show the settings window."""
        if self._window is not None:
            self._window.lift()
            self._window.focus_force()
            return
        
        # Create window
        self._window = tk.Tk()
        self._window.title("TRACK Settings")
        self._window.geometry("450x600")
        self._window.resizable(False, False)
        
        # Create notebook for tabs
        notebook = ttk.Notebook(self._window)
        notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Create tabs
        cursor_frame = self._create_cursor_tab(notebook)
        gesture_frame = self._create_gesture_tab(notebook)
        scroll_frame = self._create_scroll_tab(notebook)
        general_frame = self._create_general_tab(notebook)
        
        notebook.add(cursor_frame, text="Cursor")
        notebook.add(gesture_frame, text="Gestures")
        notebook.add(scroll_frame, text="Scroll")
        notebook.add(general_frame, text="General")
        
        # Create buttons
        button_frame = ttk.Frame(self._window)
        button_frame.pack(fill=tk.X, padx=10, pady=10)
        
        ttk.Button(button_frame, text="Save", command=self._save).pack(side=tk.RIGHT, padx=5)
        ttk.Button(button_frame, text="Cancel", command=self._close).pack(side=tk.RIGHT, padx=5)
        ttk.Button(button_frame, text="Reset to Defaults", command=self._reset).pack(side=tk.LEFT)
        
        # Handle window close
        self._window.protocol("WM_DELETE_WINDOW", self._close)
        
        # Start main loop
        self._window.mainloop()
    
    def _create_cursor_tab(self, parent) -> ttk.Frame:
        """Create cursor settings tab."""
        frame = ttk.Frame(parent, padding=10)
        
        # Smoothing
        row = 0
        ttk.Label(frame, text="Cursor Smoothing:").grid(row=row, column=0, sticky=tk.W, pady=5)
        self._widgets['cursor_smoothing'] = tk.DoubleVar(value=self._config_manager.settings.cursor_smoothing)
        scale = ttk.Scale(frame, from_=0.0, to=1.0, variable=self._widgets['cursor_smoothing'], orient=tk.HORIZONTAL, length=200)
        scale.grid(row=row, column=1, sticky=tk.W, pady=5)
        ttk.Label(frame, text="(0=none, 1=max)").grid(row=row, column=2, sticky=tk.W, padx=5)
        
        # Sensitivity
        row += 1
        ttk.Label(frame, text="Movement Sensitivity:").grid(row=row, column=0, sticky=tk.W, pady=5)
        self._widgets['movement_sensitivity'] = tk.DoubleVar(value=self._config_manager.settings.movement_sensitivity)
        scale = ttk.Scale(frame, from_=0.5, to=2.0, variable=self._widgets['movement_sensitivity'], orient=tk.HORIZONTAL, length=200)
        scale.grid(row=row, column=1, sticky=tk.W, pady=5)
        ttk.Label(frame, text="(0.5-2.0x)").grid(row=row, column=2, sticky=tk.W, padx=5)
        
        # Edge slowdown
        row += 1
        ttk.Label(frame, text="Edge Slowdown Margin:").grid(row=row, column=0, sticky=tk.W, pady=5)
        self._widgets['edge_slowdown_margin'] = tk.IntVar(value=self._config_manager.settings.edge_slowdown_margin)
        spinbox = ttk.Spinbox(frame, from_=0, to=200, textvariable=self._widgets['edge_slowdown_margin'], width=10)
        spinbox.grid(row=row, column=1, sticky=tk.W, pady=5)
        ttk.Label(frame, text="pixels").grid(row=row, column=2, sticky=tk.W, padx=5)
        
        # Description
        row += 1
        desc = ttk.Label(frame, text="Higher smoothing = more stable but less responsive cursor.\n"
                                     "Edge slowdown helps with precision near screen edges.",
                        wraplength=400, justify=tk.LEFT)
        desc.grid(row=row, column=0, columnspan=3, sticky=tk.W, pady=20)
        
        return frame
    
    def _create_gesture_tab(self, parent) -> ttk.Frame:
        """Create gesture settings tab."""
        frame = ttk.Frame(parent, padding=10)
        
        row = 0
        
        # Left click threshold
        ttk.Label(frame, text="Left Click Threshold:").grid(row=row, column=0, sticky=tk.W, pady=5)
        self._widgets['left_click_threshold'] = tk.DoubleVar(value=self._config_manager.settings.left_click_threshold)
        spinbox = ttk.Spinbox(frame, from_=20, to=100, textvariable=self._widgets['left_click_threshold'], width=10)
        spinbox.grid(row=row, column=1, sticky=tk.W, pady=5)
        ttk.Label(frame, text="pixels").grid(row=row, column=2, sticky=tk.W, padx=5)
        
        # Drag hold threshold
        row += 1
        ttk.Label(frame, text="Drag Hold Threshold:").grid(row=row, column=0, sticky=tk.W, pady=5)
        self._widgets['drag_hold_threshold'] = tk.IntVar(value=self._config_manager.settings.drag_hold_threshold)
        spinbox = ttk.Spinbox(frame, from_=100, to=1000, increment=50, textvariable=self._widgets['drag_hold_threshold'], width=10)
        spinbox.grid(row=row, column=1, sticky=tk.W, pady=5)
        ttk.Label(frame, text="ms").grid(row=row, column=2, sticky=tk.W, padx=5)
        
        # Double click window
        row += 1
        ttk.Label(frame, text="Double-Click Window:").grid(row=row, column=0, sticky=tk.W, pady=5)
        self._widgets['double_click_window'] = tk.IntVar(value=self._config_manager.settings.double_click_window)
        spinbox = ttk.Spinbox(frame, from_=200, to=1000, increment=50, textvariable=self._widgets['double_click_window'], width=10)
        spinbox.grid(row=row, column=1, sticky=tk.W, pady=5)
        ttk.Label(frame, text="ms").grid(row=row, column=2, sticky=tk.W, padx=5)
        
        # Right click hold
        row += 1
        ttk.Label(frame, text="Right-Click Hold Duration:").grid(row=row, column=0, sticky=tk.W, pady=5)
        self._widgets['right_click_hold_duration'] = tk.IntVar(value=self._config_manager.settings.right_click_hold_duration)
        spinbox = ttk.Spinbox(frame, from_=200, to=1000, increment=50, textvariable=self._widgets['right_click_hold_duration'], width=10)
        spinbox.grid(row=row, column=1, sticky=tk.W, pady=5)
        ttk.Label(frame, text="ms").grid(row=row, column=2, sticky=tk.W, padx=5)
        
        # Click cooldown
        row += 1
        ttk.Label(frame, text="Click Cooldown:").grid(row=row, column=0, sticky=tk.W, pady=5)
        self._widgets['click_cooldown'] = tk.IntVar(value=self._config_manager.settings.click_cooldown)
        spinbox = ttk.Spinbox(frame, from_=50, to=500, increment=25, textvariable=self._widgets['click_cooldown'], width=10)
        spinbox.grid(row=row, column=1, sticky=tk.W, pady=5)
        ttk.Label(frame, text="ms").grid(row=row, column=2, sticky=tk.W, padx=5)
        
        # Description
        row += 1
        desc = ttk.Label(frame, text="Adjust these values if gestures feel too sensitive or not sensitive enough.\n"
                                     "Lower thresholds = easier to trigger.",
                        wraplength=400, justify=tk.LEFT)
        desc.grid(row=row, column=0, columnspan=3, sticky=tk.W, pady=20)
        
        return frame
    
    def _create_scroll_tab(self, parent) -> ttk.Frame:
        """Create scroll settings tab."""
        frame = ttk.Frame(parent, padding=10)
        
        row = 0
        
        # Scroll sensitivity
        ttk.Label(frame, text="Scroll Sensitivity:").grid(row=row, column=0, sticky=tk.W, pady=5)
        self._widgets['scroll_sensitivity'] = tk.DoubleVar(value=self._config_manager.settings.scroll_sensitivity)
        scale = ttk.Scale(frame, from_=0.1, to=3.0, variable=self._widgets['scroll_sensitivity'], orient=tk.HORIZONTAL, length=200)
        scale.grid(row=row, column=1, sticky=tk.W, pady=5)
        ttk.Label(frame, text="(0.1-3.0x)").grid(row=row, column=2, sticky=tk.W, padx=5)
        
        # Scroll max speed
        row += 1
        ttk.Label(frame, text="Max Scroll Speed:").grid(row=row, column=0, sticky=tk.W, pady=5)
        self._widgets['scroll_max_speed'] = tk.DoubleVar(value=self._config_manager.settings.scroll_max_speed if hasattr(self._config_manager.settings, 'scroll_max_speed') else 50.0)
        spinbox = ttk.Spinbox(frame, from_=10, to=100, increment=5, textvariable=self._widgets['scroll_max_speed'], width=10)
        spinbox.grid(row=row, column=1, sticky=tk.W, pady=5)
        ttk.Label(frame, text="units").grid(row=row, column=2, sticky=tk.W, padx=5)
        
        # Description
        row += 1
        desc = ttk.Label(frame, text="Higher sensitivity and max speed = faster scrolling.\n"
                                     "Use two fingers (index + middle) to scroll.",
                        wraplength=400, justify=tk.LEFT)
        desc.grid(row=row, column=0, columnspan=3, sticky=tk.W, pady=20)
        
        return frame
    
    def _create_general_tab(self, parent) -> ttk.Frame:
        """Create general settings tab."""
        frame = ttk.Frame(parent, padding=10)
        
        row = 0
        
        # Handedness
        ttk.Label(frame, text="Hand Preference:").grid(row=row, column=0, sticky=tk.W, pady=5)
        self._widgets['handedness'] = tk.StringVar(value=self._config_manager.settings.handedness)
        hand_frame = ttk.Frame(frame)
        hand_frame.grid(row=row, column=1, sticky=tk.W, pady=5)
        ttk.Radiobutton(hand_frame, text="Right Hand", variable=self._widgets['handedness'], value="right").pack(side=tk.LEFT)
        ttk.Radiobutton(hand_frame, text="Left Hand", variable=self._widgets['handedness'], value="left").pack(side=tk.LEFT, padx=10)
        
        # Pause hotkey
        row += 1
        ttk.Label(frame, text="Pause Hotkey:").grid(row=row, column=0, sticky=tk.W, pady=5)
        self._widgets['pause_hotkey'] = tk.StringVar(value=self._config_manager.settings.pause_hotkey)
        entry = ttk.Entry(frame, textvariable=self._widgets['pause_hotkey'], width=15)
        entry.grid(row=row, column=1, sticky=tk.W, pady=5)
        
        # Debug overlay
        row += 1
        self._widgets['debug_overlay'] = tk.BooleanVar(value=self._config_manager.settings.debug_overlay)
        ttk.Checkbutton(frame, text="Show Debug Overlay", variable=self._widgets['debug_overlay']).grid(row=row, column=0, columnspan=2, sticky=tk.W, pady=5)
        
        # Camera preview
        row += 1
        self._widgets['show_camera_preview'] = tk.BooleanVar(value=self._config_manager.settings.show_camera_preview)
        ttk.Checkbutton(frame, text="Show Camera Preview", variable=self._widgets['show_camera_preview']).grid(row=row, column=0, columnspan=2, sticky=tk.W, pady=5)
        
        # Camera index
        row += 1
        ttk.Label(frame, text="Camera Index:").grid(row=row, column=0, sticky=tk.W, pady=5)
        self._widgets['camera_index'] = tk.IntVar(value=self._config_manager.settings.camera_index)
        spinbox = ttk.Spinbox(frame, from_=0, to=5, textvariable=self._widgets['camera_index'], width=10)
        spinbox.grid(row=row, column=1, sticky=tk.W, pady=5)
        
        # Description
        row += 1
        desc = ttk.Label(frame, text="Select your dominant hand for better tracking.\n"
                                     "Camera index 0 is usually the built-in webcam.",
                        wraplength=400, justify=tk.LEFT)
        desc.grid(row=row, column=0, columnspan=3, sticky=tk.W, pady=20)
        
        return frame
    
    def _save(self):
        """Save settings."""
        try:
            # Update config from widgets
            for key, var in self._widgets.items():
                value = var.get()
                if hasattr(self._config_manager.settings, key):
                    setattr(self._config_manager.settings, key, value)
            
            # Save to file
            self._config_manager.save_settings()
            
            # Notify callback
            if self._on_save:
                self._on_save()
            
            messagebox.showinfo("Settings", "Settings saved successfully!")
            
        except Exception as e:
            logger.error(f"Failed to save settings: {e}")
            messagebox.showerror("Error", f"Failed to save settings: {e}")
    
    def _reset(self):
        """Reset settings to defaults."""
        if messagebox.askyesno("Reset Settings", "Are you sure you want to reset all settings to defaults?"):
            self._config_manager.reset_to_defaults()
            self._close()
            self.show()  # Reopen with defaults
    
    def _close(self):
        """Close the settings window."""
        if self._window:
            self._window.destroy()
            self._window = None
    
    def is_open(self) -> bool:
        """Check if the window is open."""
        return self._window is not None
