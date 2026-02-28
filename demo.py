"""
Autofire Sentinel - Software Demo (no hardware required)
---------------------------------------------------------
Controls:
  S  - simulate smoke sensor spike
  T  - simulate temperature spike
  R  - reset simulated sensors to normal
  Q  - quit
"""

import cv2
import time
import math
import random
import datetime
import argparse
from collections import deque
from ultralytics import YOLO
from fusion import FusionEngine, FusionState


# ── Colours ──────────────────────────────────────────────────────────────────
C_GREEN   = (50,  200,  50)
C_ORANGE  = (0,   165, 255)
C_RED     = (0,    40, 220)
C_WHITE   = (230, 230, 230)
C_DARK    = (25,   25,  25)
C_PANEL   = (35,   35,  35)
C_FIRE    = (0,    60, 255)
C_SMOKE   = (130, 130, 130)

STATE_COLOR = {
    FusionState.NORMAL: C_GREEN,
    FusionState.ALERT:  C_ORANGE,
    FusionState.ALARM:  C_RED,
}

PANEL_W = 280   # right-side dashboard width
CAM_W, CAM_H = 640, 480


# ── Simulated sensor ──────────────────────────────────────────────────────────
class SimSensor:
    def __init__(self):
        self.smoke_baseline = 300
        self.smoke_raw   = float(self.smoke_baseline)
        self.temperature = 28.0
        self._smoke_spike = False
        self._temp_spike  = False
        self.smoke_thresh = self.smoke_baseline * 1.25
        self.temp_thresh  = 45.0

    def spike_smoke(self):  self._smoke_spike = True
    def spike_temp(self):   self._temp_spike  = True
    def reset(self):
        self._smoke_spike = False
        self._temp_spike  = False

    def tick(self):
        # Realistic noise around baseline or spike
        if self._smoke_spike:
            target_smoke = self.smoke_baseline * 1.55
            target_temp  = self.temperature     # smoke alone, temp unaffected
        elif self._temp_spike:
            target_smoke = self.smoke_baseline * 1.40
            target_temp  = 52.0
        else:
            target_smoke = self.smoke_baseline
            target_temp  = 28.0

        # Exponential smoothing + noise
        self.smoke_raw   += (target_smoke - self.smoke_raw)   * 0.15 + random.uniform(-4, 4)
        self.temperature += (target_temp  - self.temperature) * 0.10 + random.uniform(-0.1, 0.1)

        return {
            "smoke_raw":       int(self.smoke_raw),
            "temperature":     round(self.temperature, 1),
            "smoke_triggered": self.smoke_raw   > self.smoke_thresh,
            "temp_triggered":  self.temperature > self.temp_thresh,
        }


# ── Drawing helpers ───────────────────────────────────────────────────────────
def bar(panel, x, y, w, h, value, vmin, vmax, color, label):
    pct = max(0.0, min(1.0, (value - vmin) / (vmax - vmin)))
    cv2.rectangle(panel, (x, y), (x + w, y + h), (60, 60, 60), -1)
    filled = int(w * pct)
    cv2.rectangle(panel, (x, y), (x + filled, y + h), color, -1)
    cv2.rectangle(panel, (x, y), (x + w, y + h), (100, 100, 100), 1)
    cv2.putText(panel, label, (x, y - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.42, C_WHITE, 1)
    cv2.putText(panel, str(value), (x + w + 6, y + h - 2),
                cv2.FONT_HERSHEY_SIMPLEX, 0.42, C_WHITE, 1)


def state_bubble(panel, cx, cy, r, state, label, active):
    color = STATE_COLOR[state] if active else (60, 60, 60)
    thick = -1 if active else 2
    cv2.circle(panel, (cx, cy), r, color, thick)
    if active:
        cv2.circle(panel, (cx, cy), r + 3, color, 1)
    cv2.putText(panel, label, (cx - len(label) * 5, cy + 5),
                cv2.FONT_HERSHEY_SIMPLEX, 0.38, C_WHITE if active else (90, 90, 90), 1)


def arrow(panel, p1, p2):
    cv2.arrowedLine(panel, p1, p2, (80, 80, 80), 1, tipLength=0.3)


def draw_log(panel, log_lines, y_start):
    cv2.putText(panel, "Event Log", (10, y_start),
                cv2.FONT_HERSHEY_SIMPLEX, 0.45, (150, 150, 150), 1)
    for i, line in enumerate(log_lines):
        cv2.putText(panel, line, (10, y_start + 18 + i * 16),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.35, (160, 160, 160), 1)


def build_panel(h, sensor_data, state, log_lines):
    panel = cv2.rectangle(
        __import__("numpy").zeros((h, PANEL_W, 3), dtype="uint8"),
        (0, 0), (PANEL_W - 1, h - 1), C_PANEL, -1)

    # Title
    cv2.putText(panel, "Autofire Sentinel", (10, 24),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, C_WHITE, 1)
    cv2.putText(panel, "[ DEMO MODE ]", (10, 42),
                cv2.FONT_HERSHEY_SIMPLEX, 0.4, C_ORANGE, 1)
    cv2.line(panel, (10, 50), (PANEL_W - 10, 50), (70, 70, 70), 1)

    # Sensor bars
    bar(panel, 10, 80,  230, 18, sensor_data["smoke_raw"],
        0, 700, C_ORANGE if sensor_data["smoke_triggered"] else (80, 140, 200),
        "Smoke (MQ-2 ADC)")
    cv2.putText(panel, f"thresh {int(300 * 1.25)}", (10, 108),
                cv2.FONT_HERSHEY_SIMPLEX, 0.32, (120, 120, 120), 1)

    bar(panel, 10, 130, 230, 18, sensor_data["temperature"],
        15, 70, C_RED if sensor_data["temp_triggered"] else (80, 180, 140),
        "Temperature (C)")
    cv2.putText(panel, "thresh 45C", (10, 158),
                cv2.FONT_HERSHEY_SIMPLEX, 0.32, (120, 120, 120), 1)

    cv2.line(panel, (10, 170), (PANEL_W - 10, 170), (70, 70, 70), 1)

    # State machine diagram
    cv2.putText(panel, "Fusion State Machine", (10, 190),
                cv2.FONT_HERSHEY_SIMPLEX, 0.42, (150, 150, 150), 1)
    bx, by = [50, 140, 230], 225
    r = 28
    arrow(panel, (bx[0] + r, by),     (bx[1] - r, by))
    arrow(panel, (bx[1] + r, by),     (bx[2] - r, by))
    arrow(panel, (bx[2] - r, by + 5), (bx[0] + r, by + 5))

    state_bubble(panel, bx[0], by, r, FusionState.NORMAL, "NORMAL",
                 state == FusionState.NORMAL)
    state_bubble(panel, bx[1], by, r, FusionState.ALERT,  "ALERT",
                 state == FusionState.ALERT)
    state_bubble(panel, bx[2], by, r, FusionState.ALARM,  "ALARM",
                 state == FusionState.ALARM)

    cv2.putText(panel, "V|S", (85, by - 12),
                cv2.FONT_HERSHEY_SIMPLEX, 0.32, (120, 120, 120), 1)
    cv2.putText(panel, "V&S", (172, by - 12),
                cv2.FONT_HERSHEY_SIMPLEX, 0.32, (120, 120, 120), 1)

    # Current state badge
    sc = STATE_COLOR[state]
    cv2.rectangle(panel, (10, 265), (PANEL_W - 10, 290), sc, -1)
    label = f"  STATE: {state.value}"
    cv2.putText(panel, label, (15, 283),
                cv2.FONT_HERSHEY_SIMPLEX, 0.55, C_DARK, 2)

    cv2.line(panel, (10, 298), (PANEL_W - 10, 298), (70, 70, 70), 1)

    # Controls hint
    cv2.putText(panel, "Keys: S=smoke  T=temp  R=reset  Q=quit",
                (10, 315), cv2.FONT_HERSHEY_SIMPLEX, 0.33, (100, 100, 100), 1)

    cv2.line(panel, (10, 325), (PANEL_W - 10, 325), (70, 70, 70), 1)

    draw_log(panel, log_lines, 333)

    return panel


def overlay_alarm(frame):
    import numpy as np
    pulse = 0.08 + 0.07 * math.sin(time.time() * 6)
    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (frame.shape[1], frame.shape[0]), (0, 0, 200), -1)
    cv2.addWeighted(overlay, pulse, frame, 1 - pulse, 0, frame)
    cv2.putText(frame, "!! FIRE / SMOKE ALARM !!",
                (60, frame.shape[0] // 2),
                cv2.FONT_HERSHEY_DUPLEX, 1.0, (0, 0, 255), 3)


# ── Main ──────────────────────────────────────────────────────────────────────
def main(args):
    import numpy as np

    model   = YOLO(args.model)
    sensor  = SimSensor()
    fusion  = FusionEngine(confidence_threshold=args.conf, temporal_window=2.5)
    log_q   = deque(maxlen=8)

    def log(msg):
        ts = datetime.datetime.now().strftime("%H:%M:%S")
        log_q.appendleft(f"{ts}  {msg}")
        print(f"[{ts}] {msg}")

    cap = cv2.VideoCapture(args.camera)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH,  CAM_W)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAM_H)

    prev_state = FusionState.NORMAL
    log("System started")

    while True:
        ret, frame = cap.read()
        if not ret:
            frame = np.zeros((CAM_H, CAM_W, 3), dtype="uint8")
            cv2.putText(frame, "No camera", (200, 240),
                        cv2.FONT_HERSHEY_SIMPLEX, 1, C_WHITE, 2)

        # Vision
        results = model(frame, conf=args.conf, verbose=False)[0]
        detections = []
        vision_detected = False
        for box in results.boxes:
            cls_name = model.names[int(box.cls[0])].lower()
            if cls_name in ("fire", "smoke"):
                conf = float(box.conf[0])
                x1, y1, x2, y2 = map(int, box.xyxy[0])
                detections.append((x1, y1, x2, y2, conf, cls_name))
                vision_detected = True

        # Sensor tick
        sd = sensor.tick()
        sensor_triggered = sd["smoke_triggered"] or sd["temp_triggered"]

        # Fusion
        state = fusion.update(vision_detected, sensor_triggered)

        if state != prev_state:
            log(f"{prev_state.value} -> {state.value}")
            prev_state = state

        # Draw bounding boxes on camera frame
        for x1, y1, x2, y2, conf, cls_name in detections:
            c = C_FIRE if cls_name == "fire" else C_SMOKE
            cv2.rectangle(frame, (x1, y1), (x2, y2), c, 2)
            cv2.putText(frame, f"{cls_name} {conf:.2f}", (x1, y1 - 6),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, c, 2)

        # Vision / sensor indicators on camera frame
        vi_col = C_GREEN if vision_detected else (60, 60, 60)
        se_col = C_GREEN if sensor_triggered else (60, 60, 60)
        cv2.putText(frame, "Vision", (10, CAM_H - 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, vi_col, 2)
        cv2.circle(frame, (75, CAM_H - 45), 7, vi_col, -1)
        cv2.putText(frame, "Sensor", (90, CAM_H - 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, se_col, 2)
        cv2.circle(frame, (158, CAM_H - 45), 7, se_col, -1)

        if state == FusionState.ALARM:
            overlay_alarm(frame)

        # Build dashboard panel
        panel = build_panel(CAM_H, sd, state, list(log_q))

        # Stitch frame + panel
        display = np.hstack([frame, panel])

        cv2.imshow("Autofire Sentinel — Demo", display)

        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            break
        elif key == ord("s"):
            sensor.spike_smoke()
            log("Smoke sensor spiked (sim)")
        elif key == ord("t"):
            sensor.spike_temp()
            log("Temp sensor spiked (sim)")
        elif key == ord("r"):
            sensor.reset()
            log("Sensors reset to normal")

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Autofire Sentinel Demo")
    parser.add_argument("--model",  default="yolov8n.pt")
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--conf",   type=float, default=0.45)
    main(parser.parse_args())
