"""
Autofire Sentinel - Main Entry Point
Vision-Sensor Fusion Based Real-Time Fire and Smoke Detection using YOLOv8
"""

import cv2
import time
import logging
import argparse
import datetime
from ultralytics import YOLO

from fusion import FusionEngine, FusionState
from sensor_module import SensorModule

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("detection_log.csv"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

# Colours for bounding boxes and HUD
STATE_COLOURS = {
    FusionState.NORMAL: (0, 200, 0),
    FusionState.ALERT:  (0, 165, 255),
    FusionState.ALARM:  (0, 0, 255),
}

CLASS_COLOURS = {
    "fire":  (0, 60, 255),
    "smoke": (120, 120, 120),
}


def draw_hud(frame, state: FusionState, detections, sensor_data: dict):
    h, w = frame.shape[:2]
    colour = STATE_COLOURS[state]

    # State banner
    cv2.rectangle(frame, (0, 0), (w, 40), (20, 20, 20), -1)
    cv2.putText(frame, f"STATE: {state.value}", (10, 28),
                cv2.FONT_HERSHEY_SIMPLEX, 0.8, colour, 2)

    # Sensor readings
    smoke_txt = f"Smoke: {sensor_data['smoke_raw']}  Temp: {sensor_data['temperature']:.1f}C"
    cv2.putText(frame, smoke_txt, (10, h - 15),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)

    # Bounding boxes
    for det in detections:
        x1, y1, x2, y2, conf, cls_name = det
        box_colour = CLASS_COLOURS.get(cls_name, (255, 255, 255))
        cv2.rectangle(frame, (x1, y1), (x2, y2), box_colour, 2)
        label = f"{cls_name} {conf:.2f}"
        cv2.putText(frame, label, (x1, y1 - 6),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, box_colour, 2)

    # Alarm overlay
    if state == FusionState.ALARM:
        overlay = frame.copy()
        cv2.rectangle(overlay, (0, 0), (w, h), (0, 0, 180), -1)
        cv2.addWeighted(overlay, 0.15, frame, 0.85, 0, frame)
        cv2.putText(frame, "FIRE / SMOKE ALARM!", (w // 2 - 180, h // 2),
                    cv2.FONT_HERSHEY_DUPLEX, 1.2, (0, 0, 255), 3)


def trigger_alert():
    """Cross-platform audio alert."""
    import sys, subprocess
    if sys.platform == "win32":
        import winsound
        winsound.Beep(1000, 500)
    else:
        subprocess.Popen(["paplay", "/usr/share/sounds/freedesktop/stereo/alarm-clock-elapsed.oga"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def log_event(state: FusionState, detections, sensor_data: dict):
    ts = datetime.datetime.now().isoformat()
    det_str = ";".join(f"{cls}@{conf:.2f}" for _, _, _, _, conf, cls in detections)
    logger.info(
        f"{ts},{state.value},{det_str},"
        f"smoke={sensor_data['smoke_raw']},"
        f"temp={sensor_data['temperature']:.1f},"
        f"smoke_flag={sensor_data['smoke_triggered']},"
        f"temp_flag={sensor_data['temp_triggered']}"
    )


def main(args):
    # --- Model ---
    model = YOLO(args.model)
    logger.info(f"Loaded model: {args.model}")

    # --- Sensors ---
    sensors = SensorModule(
        port=args.port,
        smoke_threshold_pct=args.smoke_thresh,
        temp_threshold=args.temp_thresh,
    )
    sensor_ok = sensors.connect()
    if not sensor_ok:
        logger.warning("No Arduino detected - sensor modality disabled.")

    # --- Fusion ---
    fusion = FusionEngine(
        confidence_threshold=args.conf,
        temporal_window=args.temporal_window,
    )

    # --- Camera ---
    cap = cv2.VideoCapture(args.camera)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

    prev_state = FusionState.NORMAL
    logger.info("Autofire Sentinel running. Press Q to quit.")

    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                logger.error("Camera read failed.")
                break

            # --- Vision inference ---
            results = model(frame, conf=args.conf, verbose=False)[0]
            detections = []
            vision_detected = False

            for box in results.boxes:
                cls_id = int(box.cls[0])
                cls_name = model.names[cls_id].lower()
                if cls_name in ("fire", "smoke"):
                    conf = float(box.conf[0])
                    x1, y1, x2, y2 = map(int, box.xyxy[0])
                    detections.append((x1, y1, x2, y2, conf, cls_name))
                    vision_detected = True

            # --- Sensor data ---
            sensor_data = sensors.get_readings()
            sensor_triggered = sensors.is_triggered() if sensor_ok else False

            # --- Fusion decision ---
            state = fusion.update(vision_detected, sensor_triggered)

            # --- Alerts & logging ---
            if state == FusionState.ALARM and prev_state != FusionState.ALARM:
                trigger_alert()
                log_event(state, detections, sensor_data)
                logger.warning("ALARM TRIGGERED")
            elif state != prev_state:
                log_event(state, detections, sensor_data)
            prev_state = state

            # --- Display ---
            draw_hud(frame, state, detections, sensor_data)
            cv2.imshow("Autofire Sentinel", frame)

            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

    finally:
        cap.release()
        cv2.destroyAllWindows()
        sensors.stop()
        logger.info("System shutdown.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Autofire Sentinel")
    parser.add_argument("--model",   default="yolov8n.pt",   help="YOLOv8 model weights")
    parser.add_argument("--camera",  type=int, default=0,    help="Camera index")
    parser.add_argument("--port",    default="/dev/ttyUSB0", help="Arduino serial port")
    parser.add_argument("--conf",    type=float, default=0.5, help="Detection confidence threshold")
    parser.add_argument("--smoke-thresh", dest="smoke_thresh", type=float, default=0.25)
    parser.add_argument("--temp-thresh",  dest="temp_thresh",  type=float, default=45.0)
    parser.add_argument("--temporal-window", dest="temporal_window", type=float, default=2.5)
    main(parser.parse_args())
