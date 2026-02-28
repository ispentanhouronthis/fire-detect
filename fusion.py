"""
Decision Fusion Logic - Autofire Sentinel
State machine: Normal -> Alert -> Alarm
"""

import time
from enum import Enum


class FusionState(Enum):
    NORMAL = "NORMAL"
    ALERT = "ALERT"
    ALARM = "ALARM"


class FusionEngine:
    def __init__(self, confidence_threshold=0.5, temporal_window=2.5):
        self.state = FusionState.NORMAL
        self.confidence_threshold = confidence_threshold
        self.temporal_window = temporal_window  # seconds
        self.alert_start_time = None
        self.clear_start_time = None
        self.clear_duration = 5.0  # seconds both must be clear to return to Normal

    def update(self, vision_detected: bool, sensor_triggered: bool) -> FusionState:
        now = time.time()

        if self.state == FusionState.NORMAL:
            if vision_detected or sensor_triggered:
                self.state = FusionState.ALERT
                self.alert_start_time = now
                self.clear_start_time = None

        elif self.state == FusionState.ALERT:
            # Both modalities must confirm within temporal window
            time_in_alert = now - self.alert_start_time
            if vision_detected and sensor_triggered and time_in_alert <= self.temporal_window:
                self.state = FusionState.ALARM
                self.clear_start_time = None
            elif not vision_detected and not sensor_triggered:
                if self.clear_start_time is None:
                    self.clear_start_time = now
                elif now - self.clear_start_time >= self.clear_duration:
                    self.state = FusionState.NORMAL
                    self.alert_start_time = None
            else:
                self.clear_start_time = None
                # Reset alert window if only one keeps triggering
                if time_in_alert > self.temporal_window:
                    self.alert_start_time = now

        elif self.state == FusionState.ALARM:
            if not vision_detected and not sensor_triggered:
                if self.clear_start_time is None:
                    self.clear_start_time = now
                elif now - self.clear_start_time >= self.clear_duration:
                    self.state = FusionState.NORMAL
                    self.alert_start_time = None
                    self.clear_start_time = None
            else:
                self.clear_start_time = None

        return self.state
