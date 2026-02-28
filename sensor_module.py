"""
Arduino Serial Interface - Autofire Sentinel
Reads MQ-2 smoke sensor and DHT11/DHT22 temperature sensor
"""

import serial
import threading
import time
import logging

logger = logging.getLogger(__name__)


class SensorModule:
    def __init__(self, port="/dev/ttyUSB0", baud_rate=9600,
                 smoke_threshold_pct=0.25, temp_threshold=45.0):
        self.port = port
        self.baud_rate = baud_rate
        self.smoke_threshold_pct = smoke_threshold_pct  # % above baseline
        self.temp_threshold = temp_threshold  # degrees C

        self.smoke_raw = 0
        self.temperature = 0.0
        self.smoke_baseline = None
        self.smoke_triggered = False
        self.temp_triggered = False

        self._serial = None
        self._running = False
        self._thread = None
        self._lock = threading.Lock()

    def connect(self):
        try:
            self._serial = serial.Serial(self.port, self.baud_rate, timeout=2)
            self._running = True
            self._thread = threading.Thread(target=self._read_loop, daemon=True)
            self._thread.start()
            self._calibrate()
            logger.info(f"Sensor module connected on {self.port}")
            return True
        except serial.SerialException as e:
            logger.warning(f"Serial connection failed: {e}. Running in simulation mode.")
            return False

    def _calibrate(self, duration=30):
        """Baseline calibration over 30 seconds in normal conditions."""
        logger.info("Calibrating sensors (30s)...")
        readings = []
        deadline = time.time() + duration
        while time.time() < deadline:
            with self._lock:
                if self.smoke_raw > 0:
                    readings.append(self.smoke_raw)
            time.sleep(1)
        if readings:
            self.smoke_baseline = sum(readings) / len(readings)
            logger.info(f"Smoke baseline set to {self.smoke_baseline:.1f}")

    def _read_loop(self):
        while self._running:
            try:
                line = self._serial.readline().decode("utf-8").strip()
                self._parse(line)
            except Exception as e:
                logger.debug(f"Serial read error: {e}")

    def _parse(self, line: str):
        # Expected format from Arduino: "SMOKE:512,TEMP:28.5,SMOKE_FLAG:0,TEMP_FLAG:0"
        try:
            parts = dict(p.split(":") for p in line.split(","))
            with self._lock:
                self.smoke_raw = int(parts.get("SMOKE", self.smoke_raw))
                self.temperature = float(parts.get("TEMP", self.temperature))
                self.smoke_triggered = parts.get("SMOKE_FLAG", "0") == "1"
                self.temp_triggered = parts.get("TEMP_FLAG", "0") == "1"
        except Exception:
            pass

    def is_triggered(self) -> bool:
        with self._lock:
            return self.smoke_triggered or self.temp_triggered

    def get_readings(self) -> dict:
        with self._lock:
            return {
                "smoke_raw": self.smoke_raw,
                "temperature": self.temperature,
                "smoke_triggered": self.smoke_triggered,
                "temp_triggered": self.temp_triggered,
            }

    def stop(self):
        self._running = False
        if self._serial:
            self._serial.close()
