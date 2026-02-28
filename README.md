# Autofire Sentinel
**Vision–Sensor Fusion Based Real-Time Fire and Smoke Detection using YOLOv8**

SRM Institute of Science and Technology, Chennai
Prakhar Goyal · N V S S Rishi Boda · Dr. S. Hemavathi

---

## Overview

Autofire Sentinel detects fire and smoke by fusing two independent modalities:

1. **Vision** — YOLOv8 object detection on a USB webcam feed
2. **Environmental sensors** — MQ-2 smoke sensor + DHT11/22 temperature sensor via Arduino

An alarm is only triggered when **both** modalities confirm a fire event simultaneously, which substantially reduces false alarms compared to single-modality systems.

```
USB Camera ──► YOLOv8 ──►
                          Fusion Logic ──► Alert / Alarm
Arduino ──► Smoke/Temp ──►
```

---

## Project Structure

```
fire-detect/
├── main.py                      # Full system (requires webcam + Arduino)
├── demo.py                      # Software-only local demo (simulated sensors)
├── fusion.py                    # Decision fusion state machine
├── sensor_module.py             # Arduino serial reader
├── autofire_sentinel_demo.ipynb # Google Colab notebook (recommended)
├── requirements.txt
├── arduino/
│   └── fire_sensor.ino          # Arduino sketch (MQ-2 + DHT11/22)
└── datasets/
    └── firesense/
        ├── fire_videos/
        │   ├── pos/             # Positive (fire) videos
        │   └── neg/             # Negative (normal) videos
        └── smoke_videos/
```

---

## Quick Start

### Option 1 — Google Colab (recommended, no setup needed)

1. Go to [colab.research.google.com](https://colab.research.google.com)
2. **File → Upload notebook** → select `autofire_sentinel_demo.ipynb`
3. **Runtime → Run all**

The notebook has four demo modes:

| Mode | What it does |
|------|-------------|
| **A — Webcam** | Opens browser camera, run detection on a captured frame |
| **B — Video** | Upload any `.mp4`/`.avi`, get annotated output video |
| **C — Image** | Upload or use test images, drag sensor sliders |
| **D — Dataset** | Evaluate on FireSense dataset, shows detection rate + confusion matrix |

**For Mode D**, upload the FireSense zip or mount Google Drive and set `DATASET_ROOT`.

---

### Option 2 — Local demo (no Arduino required)

```bash
# 1. Create and activate virtual environment
python -m venv venv
source venv/bin/activate        # Linux/macOS
# venv\Scripts\activate         # Windows

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run the demo
QT_QPA_PLATFORM=xcb python demo.py
```

**Controls in the demo window:**

| Key | Action |
|-----|--------|
| `S` | Simulate smoke sensor spike |
| `T` | Simulate temperature spike |
| `R` | Reset sensors to normal |
| `Q` | Quit |

If the webcam doesn't open, try `--camera 1`:
```bash
QT_QPA_PLATFORM=xcb python demo.py --camera 1
```

---

### Option 3 — Full system (webcam + Arduino)

**Hardware required:**
- USB webcam
- Arduino Uno/Nano
- MQ-2 smoke sensor
- DHT11 or DHT22 temperature sensor

**Arduino setup:**
1. Open `arduino/fire_sensor.ino` in Arduino IDE
2. Install the **DHT sensor library** (Tools → Manage Libraries → search "DHT sensor library" by Adafruit)
3. Upload to Arduino
4. Note the serial port (e.g. `/dev/ttyUSB0` on Linux, `COM3` on Windows)

**Run:**
```bash
source venv/bin/activate
python main.py --model yolov8n.pt --port /dev/ttyUSB0
```

All options:
```
--model       YOLOv8 weights file     (default: yolov8n.pt)
--camera      Camera index            (default: 0)
--port        Arduino serial port     (default: /dev/ttyUSB0)
--conf        Detection confidence    (default: 0.5)
--smoke-thresh  Smoke threshold %     (default: 0.25)
--temp-thresh   Temperature threshold (default: 45.0)
--temporal-window  Fusion time window (default: 2.5s)
```

---

## Fusion Logic

The system uses a three-state machine:

```
          Vision OR Sensor          Vision AND Sensor
NORMAL ─────────────────► ALERT ─────────────────────► ALARM
  ▲                          │                            │
  └──────────── Both clear for 5s ──────────────────────┘
```

- **NORMAL** → **ALERT**: either vision or sensor triggers
- **ALERT** → **ALARM**: both confirm within 2.5 second temporal window
- **ALARM** → **NORMAL**: both clear for 5 seconds

A visual false positive (e.g. orange lighting) reaches ALERT but not ALARM because sensors don't corroborate. A sensor false positive (e.g. cooking smoke) similarly stays at ALERT without visual confirmation.

---

## Dataset

The project uses the **FireSense** dataset:
- `datasets/firesense/fire_videos/pos/` — 11 fire videos
- `datasets/firesense/fire_videos/neg/` — 16 normal videos

Run Mode D in the Colab notebook to evaluate detection rate and false positive rate across all videos.

---

## Dependencies

| Package | Version | Purpose |
|---------|---------|---------|
| ultralytics | ≥8.0 | YOLOv8 inference |
| opencv-python | ≥4.8 | Video capture and annotation |
| pyserial | ≥3.5 | Arduino serial communication |

Install: `pip install -r requirements.txt`
