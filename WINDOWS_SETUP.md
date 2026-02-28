# Running Autofire Sentinel on Windows

This guide covers every difference between the Arch Linux development environment and Windows.

---

## 1. Install Prerequisites

### Python
Download and install Python 3.10 or newer from [python.org](https://www.python.org/downloads/).

During installation, **check "Add Python to PATH"** — this is easy to miss.

Verify in a new terminal:
```
python --version
```

### Git (optional)
If you want to clone rather than copy the folder:
Download from [git-scm.com](https://git-scm.com/download/win) and install with defaults.

### FFmpeg (needed for Colab video re-encoding in Mode B)
FFmpeg is only needed if you run the notebook locally via Jupyter. Colab already has it.

If you need it locally:
1. Download a build from [ffmpeg.org](https://ffmpeg.org/download.html) (get the "essentials" build)
2. Extract the zip, e.g. to `C:\ffmpeg`
3. Add `C:\ffmpeg\bin` to your system PATH:
   - Search "environment variables" in the Start menu
   - Edit the `Path` variable under System Variables
   - Add `C:\ffmpeg\bin`
4. Verify: open a new terminal and run `ffmpeg -version`

---

## 2. Create the Virtual Environment

Open **Command Prompt** or **PowerShell** in the project folder:

```
cd path\to\fire-detect
python -m venv venv
```

Activate it:
```
# Command Prompt
venv\Scripts\activate.bat

# PowerShell
venv\Scripts\Activate.ps1
```

> **PowerShell execution policy error?** Run this once:
> ```
> Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
> ```

Install dependencies:
```
pip install -r requirements.txt
```

---

## 3. Run the Local Demo

On Linux the demo needed `QT_QPA_PLATFORM=xcb` to work around a Wayland issue.
**On Windows this is not needed** — just run it directly:

```
python demo.py
```

If your webcam isn't index 0:
```
python demo.py --camera 1
```

Controls are the same: `S` = smoke spike, `T` = temp spike, `R` = reset, `Q` = quit.

---

## 4. Run the Full System (with Arduino)

### Find the Arduino COM port
1. Connect the Arduino via USB
2. Open **Device Manager** (search in Start menu)
3. Expand **Ports (COM & LPT)**
4. Look for **USB Serial Device** or **Arduino Uno** — note the port, e.g. `COM3`

### Run
```
python main.py --port COM3
```

Replace `COM3` with your actual port number.

---

## 5. Arduino IDE Setup

1. Download Arduino IDE from [arduino.cc](https://www.arduino.cc/en/software)
2. Open `arduino\fire_sensor.ino`
3. Install the DHT library:
   - Tools → Manage Libraries
   - Search **DHT sensor library** by Adafruit → Install
   - Also install **Adafruit Unified Sensor** if prompted
4. Select your board: Tools → Board → Arduino Uno (or Nano)
5. Select your port: Tools → Port → COM3 (whichever showed in Device Manager)
6. Upload

---

## 6. Colab Notebook (no changes needed)

The Colab notebook `autofire_sentinel_demo.ipynb` runs on Google's servers — it works identically on Windows, Linux, or macOS. Just upload it to Colab and run.

---

## 7. Differences Summary

| Thing | Arch Linux | Windows |
|-------|-----------|---------|
| Activate venv | `source venv/bin/activate` | `venv\Scripts\activate.bat` |
| Run demo | `QT_QPA_PLATFORM=xcb python demo.py` | `python demo.py` |
| Arduino port | `/dev/ttyUSB0` | `COM3` (check Device Manager) |
| Path separator | `/` | `\` (Python handles this automatically) |
| FFmpeg | Usually pre-installed | Manual install required |
| Audio alerts | Uses `paplay` | Uses `winsound` (built into Python) |

---

## 8. Common Windows Issues

**`pip` not found**
Make sure Python was added to PATH during install. Alternatively use `python -m pip install ...`.

**Camera opens but shows black screen**
Try different camera indices:
```
python demo.py --camera 0
python demo.py --camera 1
python demo.py --camera 2
```

Some laptops have an integrated IR camera at index 0 and the real webcam at index 1.

**Arduino not detected / serial error**
- Make sure the Arduino IDE is closed when running the Python script (both can't hold the port at the same time)
- Try unplugging and replugging the Arduino
- Check Device Manager for the correct COM number

**`pyserial` can't open port**
Run the terminal as Administrator, or check that no other program is using the port.

**Slow inference / low FPS**
YOLOv8 will use the CPU by default. To enable GPU acceleration if you have an NVIDIA GPU:
```
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu121
```
Then re-run. The model auto-detects CUDA.
