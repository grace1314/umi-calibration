#!/usr/bin/env python3
"""UMI Tools device service: GPIO-key rosbag control and low-rate web preview."""

from __future__ import annotations

import hashlib
import io
import json
import os
import shutil
import signal
import socket
import struct
import subprocess
import threading
import time
from dataclasses import asdict, dataclass
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Dict, Optional, Tuple
from urllib.parse import parse_qs, urlparse

import rospy
import rosbag
from PIL import Image
from sensor_msgs.msg import CompressedImage, Imu


APP_ROOT = Path(os.environ.get("UMITOOLS_ROOT", "/opt/umitools"))
CONFIG_PATH = Path(os.environ.get("UMITOOLS_CONFIG", APP_ROOT / "config.json"))
WEB_PATH = APP_ROOT / "frontend" / "index.html"

CAMERAS = {
    "left": "/fisheye/left/image_raw/compressed",
    "right": "/fisheye/right/image_raw/compressed",
    "bleft": "/fisheye/bleft/image_raw/compressed",
    "bright": "/fisheye/bright/image_raw/compressed",
}
IMU_TOPIC = "/imu_data_raw"
CAPTURE_MODES = {
    "camera_only": {
        "label": "仅四目鱼眼相机",
        "topics": [*CAMERAS.values()],
    },
    "imu_only": {
        "label": "仅原始 IMU",
        "topics": [IMU_TOPIC],
    },
    "cam_imu": {
        "label": "四目鱼眼相机 + IMU",
        "topics": [*CAMERAS.values(), IMU_TOPIC],
    },
    "calibration_single": {
        "label": "标定单帧（仅四目）",
        "topics": [*CAMERAS.values()],
        "single_frame": True,
    },
}

EV_KEY = 0x01
KEY_STOP = 128
KEY_RECORD = 167
INPUT_EVENT = struct.Struct("llHHI")

DEFAULT_CONFIG = {
    "bind": "0.0.0.0",
    "port": 8080,
    "record_root": "/mnt/sdcard/UMIdata",
    "preview_fps": 3,
    "preview_width": 640,
    "preview_scale_divisor": 4,
    "preview_quality": 55,
    "minimum_free_gb": 2.0,
    "split_size_mb": 0,
    "capture_mode": "camera_only",
    "camera_ae_mode": "manual",
    "camera_exposure_us": 6000,
    "camera_gain": 2.0,
}

EXPOSURE_MIN_US = 63
EXPOSURE_MAX_US = 10000
GAIN_MIN = 1.0
GAIN_MAX = 16.0
GAIN_STEP = 0.1
EXPOSURE_SOCKET = "/run/umitools-exposure.sock"
CAMERA_SETTLE_SECONDS = 3.0
CAMERA_STABLE_SECONDS = 2.0


def load_config() -> dict:
    config = dict(DEFAULT_CONFIG)
    if CONFIG_PATH.exists():
        config.update(json.loads(CONFIG_PATH.read_text(encoding="utf-8")))
    config["preview_fps"] = max(1, min(5, int(config["preview_fps"])))
    config["preview_width"] = max(320, min(960, int(config["preview_width"])))
    config["preview_scale_divisor"] = max(1, min(8, int(config["preview_scale_divisor"])))
    config["preview_quality"] = max(30, min(80, int(config["preview_quality"])))
    if config.get("capture_mode") not in CAPTURE_MODES:
        config["capture_mode"] = DEFAULT_CONFIG["capture_mode"]
    if config.get("camera_ae_mode") not in {"auto", "manual"}:
        config["camera_ae_mode"] = "manual"
    # Migrate the previous per-camera dictionary to the new shared control.
    # The requested calibration baseline intentionally starts at 6000 us / 2x.
    configured_exposure = config.get("camera_exposure_us", 6000)
    if isinstance(configured_exposure, dict):
        configured_exposure = 6000
    config["camera_exposure_us"] = max(
        EXPOSURE_MIN_US, min(EXPOSURE_MAX_US, int(configured_exposure))
    )
    config["camera_gain"] = max(
        GAIN_MIN, min(GAIN_MAX, float(config.get("camera_gain", 2.0)))
    )
    return config


def save_config(config: dict):
    """Persist settings atomically so power loss cannot leave partial JSON."""
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    temporary = CONFIG_PATH.with_suffix(CONFIG_PATH.suffix + ".tmp")
    temporary.write_text(
        json.dumps(config, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    os.replace(temporary, CONFIG_PATH)


def battery_status() -> dict:
    """Read the Linux power-supply interface without requiring UPower."""
    battery = Path("/sys/class/power_supply/cw221X-bat")
    charger = Path("/sys/class/power_supply/sgm4154x-charger")

    def read(path: Path, default=None):
        try:
            return path.read_text(encoding="utf-8").strip()
        except (OSError, ValueError):
            return default

    if not battery.exists():
        return {"available": False, "error": "Battery power-supply interface not found"}

    try:
        percent_text = read(battery / "capacity")
        voltage_text = read(battery / "voltage_now")
        percent = int(percent_text) if percent_text is not None else None
        voltage_v = round(int(voltage_text) / 1_000_000.0, 3) if voltage_text else None
        raw_status = read(battery / "status", "Unknown")
        labels = {
            "Charging": "充电中",
            "Discharging": "放电中",
            "Full": "已充满",
            "Not charging": "未充电",
            "Unknown": "未知",
        }
        charger_online = read(charger / "online", "0") == "1"
        # This board currently sometimes reports 0% at a normal Li-ion
        # voltage. Flag that as an uncalibrated fuel gauge instead of showing
        # a misleading empty-battery indication.
        percent_valid = percent is not None and not (
            percent == 0 and voltage_v is not None and voltage_v >= 3.5
        )
        return {
            "available": True,
            "present": read(battery / "present", "0") == "1",
            "percent": percent,
            "percent_valid": percent_valid,
            "voltage_v": voltage_v,
            "status": raw_status,
            "status_label": labels.get(raw_status, raw_status),
            "charger_online": charger_online,
            "health": read(battery / "health", "Unknown"),
            "error": "" if percent_valid else "Fuel gauge percentage is not calibrated",
        }
    except (TypeError, ValueError) as exc:
        return {"available": False, "error": str(exc)}


@dataclass
class CameraState:
    topic: str
    received: int = 0
    last_received_monotonic: float = 0.0
    last_header_stamp: float = 0.0
    source_bytes: int = 0
    preview_bytes: int = 0
    preview_width: int = 0
    preview_height: int = 0
    preview_processing_ms: float = 0.0
    error: str = ""


class PreviewManager:
    def __init__(self, config: dict):
        self.config = config
        self.lock = threading.RLock()
        self.raw: Dict[str, bytes] = {}
        self.raw_generation: Dict[str, int] = {name: 0 for name in CAMERAS}
        self.preview_generation: Dict[str, int] = {name: -1 for name in CAMERAS}
        self.preview: Dict[str, bytes] = {}
        self.message_history: Dict[str, dict[int, CompressedImage]] = {
            name: {} for name in CAMERAS
        }
        self.last_client_request = 0.0
        self.states = {name: CameraState(topic=topic) for name, topic in CAMERAS.items()}
        self.fps = config["preview_fps"]
        self.running = threading.Event()
        self.running.set()
        self.subscribers = []
        self.worker = threading.Thread(target=self._worker, name="preview-worker", daemon=True)

    def start(self):
        for name, topic in CAMERAS.items():
            self.subscribers.append(
                rospy.Subscriber(
                    topic,
                    CompressedImage,
                    self._callback,
                    callback_args=name,
                    queue_size=1,
                    buff_size=4 * 1024 * 1024,
                    tcp_nodelay=True,
                )
            )
        self.worker.start()

    def stop(self):
        self.running.clear()

    def _callback(self, msg: CompressedImage, name: str):
        data = msg.data if isinstance(msg.data, bytes) else bytes(msg.data)
        with self.lock:
            self.raw[name] = data
            history = self.message_history[name]
            history[msg.header.stamp.to_nsec()] = msg
            while len(history) > 12:
                history.pop(next(iter(history)))
            self.raw_generation[name] += 1
            state = self.states[name]
            state.received += 1
            state.last_received_monotonic = time.monotonic()
            state.last_header_stamp = msg.header.stamp.to_sec()
            state.source_bytes = len(data)

    def capture_set(self, max_age_seconds: float = 1.0, wait_seconds: float = 0.3):
        """Return the newest frame whose ROS timestamp exists on all four cameras."""
        deadline = time.monotonic() + wait_seconds
        while True:
            with self.lock:
                missing = [name for name in CAMERAS if not self.message_history[name]]
                if missing:
                    raise RuntimeError("Camera frames are not ready: " + ", ".join(missing))
                now = time.monotonic()
                stale = [
                    name for name in CAMERAS
                    if now - self.states[name].last_received_monotonic > max_age_seconds
                ]
                if stale:
                    raise RuntimeError("Camera frames are stale: " + ", ".join(stale))
                common_stamps = set.intersection(*(
                    set(self.message_history[name]) for name in CAMERAS
                ))
                if common_stamps:
                    stamp_ns = max(common_stamps)
                    messages = {
                        name: self.message_history[name][stamp_ns] for name in CAMERAS
                    }
                    stamps = {
                        name: messages[name].header.stamp.to_sec() for name in CAMERAS
                    }
                    return messages, stamps, 0.0
            if time.monotonic() >= deadline:
                raise RuntimeError("No timestamp-matched four-camera frame is available")
            time.sleep(0.005)

    def set_fps(self, fps: int):
        with self.lock:
            self.fps = max(1, min(5, int(fps)))

    def get_image(self, name: str) -> Optional[bytes]:
        with self.lock:
            self.last_client_request = time.monotonic()
            return self.preview.get(name)

    def snapshot(self) -> dict:
        now = time.monotonic()
        with self.lock:
            return {
                name: {
                    **asdict(state),
                    "online": bool(state.last_received_monotonic and now - state.last_received_monotonic < 1.0),
                    "age_ms": round((now - state.last_received_monotonic) * 1000, 1)
                    if state.last_received_monotonic else None,
                }
                for name, state in self.states.items()
            }

    def _worker(self):
        while self.running.is_set() and not rospy.is_shutdown():
            started = time.monotonic()
            with self.lock:
                client_active = started - self.last_client_request < 2.0
                names = [
                    name for name in CAMERAS
                    if name in self.raw and self.raw_generation[name] != self.preview_generation[name]
                ] if client_active else []
                samples = {
                    name: (self.raw[name], self.raw_generation[name])
                    for name in names
                }
                fps = self.fps
            for name, (encoded, generation) in samples.items():
                try:
                    image_started = time.monotonic()
                    result, width, height = self._resize(encoded)
                    with self.lock:
                        self.preview[name] = result
                        self.preview_generation[name] = generation
                        self.states[name].preview_bytes = len(result)
                        self.states[name].preview_width = width
                        self.states[name].preview_height = height
                        self.states[name].preview_processing_ms = round(
                            (time.monotonic() - image_started) * 1000, 1
                        )
                        self.states[name].error = ""
                except Exception as exc:  # preview failure must never stop recording
                    with self.lock:
                        self.states[name].error = str(exc)
            target_period = (1.0 / fps) if client_active else 0.25
            delay = max(0.01, target_period - (time.monotonic() - started))
            time.sleep(delay)

    def _resize(self, encoded: bytes) -> Tuple[bytes, int, int]:
        with Image.open(io.BytesIO(encoded)) as image:
            divisor = int(self.config["preview_scale_divisor"])
            width = max(1, image.width // divisor)
            height = max(1, image.height // divisor)
            # libjpeg can decode JPEG at 1/2, 1/4 or 1/8 resolution in the
            # DCT stage. Calling draft before load/convert avoids allocating
            # and processing a full 1920x1200 RGB frame for web preview.
            image.draft("RGB", (width, height))
            image = image.convert("RGB")
            if image.size != (width, height):
                image.thumbnail((width, height), Image.Resampling.BILINEAR)
            output = io.BytesIO()
            image.save(
                output,
                format="JPEG",
                quality=int(self.config["preview_quality"]),
                optimize=False,
            )
            return output.getvalue(), image.width, image.height


class ImuMonitor:
    def __init__(self):
        self.lock = threading.Lock()
        self.count = 0
        self.started = time.monotonic()
        self.last_received = 0.0
        self.data = {}
        self.subscriber = None

    def start(self):
        self.subscriber = rospy.Subscriber(IMU_TOPIC, Imu, self._callback, queue_size=10)

    def _callback(self, msg: Imu):
        with self.lock:
            self.count += 1
            self.last_received = time.monotonic()
            self.data = {
                "ax": msg.linear_acceleration.x,
                "ay": msg.linear_acceleration.y,
                "az": msg.linear_acceleration.z,
                "gx": msg.angular_velocity.x,
                "gy": msg.angular_velocity.y,
                "gz": msg.angular_velocity.z,
                "stamp": msg.header.stamp.to_sec(),
            }

    def snapshot(self) -> dict:
        now = time.monotonic()
        with self.lock:
            online = bool(self.last_received and now - self.last_received < 0.5)
            return {
                "online": online,
                "age_ms": round((now - self.last_received) * 1000, 1) if self.last_received else None,
                "messages": self.count,
                **self.data,
            }


class SensorServices:
    CAMERA_SERVICE = "umitools-camera.service"
    IMU_SERVICE = "umitools-imu.service"

    def __init__(self):
        self.lock = threading.RLock()
        self.last_error = ""
        self.camera_stopped_monotonic = 0.0
        self.camera_expected = True
        self.camera_ready = False
        self.camera_transitioning = True
        self.camera_state = "unknown"
        self.imu_state = "active"

    @staticmethod
    def _active(service: str) -> bool:
        try:
            result = subprocess.run(
                ["systemctl", "is-active", "--quiet", service],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=3,
            )
            return result.returncode == 0
        except Exception:
            return False

    @staticmethod
    def _systemctl(action: str, service: str):
        result = subprocess.run(
            ["systemctl", action, service],
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=30,
        )
        if result.returncode != 0:
            raise RuntimeError(f"systemctl {action} {service} failed: {result.stdout.strip()}")

    def _start_camera_stable(self, attempts: int = 3):
        self.camera_state = "activating"
        for attempt in range(1, attempts + 1):
            self._systemctl("start", self.CAMERA_SERVICE)
            deadline = time.monotonic() + CAMERA_STABLE_SECONDS
            while time.monotonic() < deadline:
                if not self._active(self.CAMERA_SERVICE):
                    break
                time.sleep(0.5)
            else:
                self.camera_state = "active"
                return
            subprocess.run(
                ["systemctl", "stop", self.CAMERA_SERVICE],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=30,
            )
            self.camera_stopped_monotonic = time.monotonic()
            if attempt < attempts:
                time.sleep(CAMERA_SETTLE_SECONDS)
        self.camera_state = "inactive"
        raise RuntimeError("Four-camera service could not stay running after 3 attempts")

    def apply_mode(self, mode: str):
        camera_needed = mode != "imu_only"
        self.camera_expected = camera_needed
        with self.lock:
            try:
                self.imu_state = "active"
                camera_active = self._active(self.CAMERA_SERVICE)
                if camera_needed and not camera_active:
                    self.camera_ready = False
                    self.camera_transitioning = True
                    settle = CAMERA_SETTLE_SECONDS - (time.monotonic() - self.camera_stopped_monotonic)
                    if self.camera_stopped_monotonic and settle > 0:
                        time.sleep(settle)
                    self._start_camera_stable()
                elif not camera_needed and camera_active:
                    self.camera_ready = False
                    self.camera_transitioning = False
                    self._systemctl("stop", self.CAMERA_SERVICE)
                    self.camera_state = "inactive"
                    self.camera_stopped_monotonic = time.monotonic()
                elif not camera_needed:
                    self.camera_ready = False
                    self.camera_transitioning = False
                    self.camera_state = "inactive"
                else:
                    # The service may already have been started externally or
                    # survived a backend restart.  Reflect that state while the
                    # caller waits for all four image streams before marking it
                    # fully ready.
                    self.camera_state = "active"
                self.last_error = ""
            except Exception as exc:
                self.last_error = str(exc)
                raise

    def restart_camera(self):
        self.camera_expected = True
        self.camera_ready = False
        self.camera_transitioning = True
        with self.lock:
            try:
                if self._active(self.CAMERA_SERVICE):
                    self._systemctl("stop", self.CAMERA_SERVICE)
                self.camera_stopped_monotonic = time.monotonic()
                time.sleep(CAMERA_SETTLE_SECONDS)
                self._start_camera_stable()
                self.last_error = ""
            except Exception as exc:
                self.last_error = str(exc)
                raise

    def mark_camera_ready(self):
        self.camera_ready = True
        self.camera_transitioning = False
        self.camera_state = "active"
        self.last_error = ""

    def mark_camera_failed(self, message: str):
        self.camera_ready = False
        self.camera_transitioning = False
        self.camera_state = "failed"
        self.last_error = message

    def snapshot(self) -> dict:
        camera_service_active = self.camera_state == "active"
        camera_ready = bool(
            self.camera_expected
            and camera_service_active
            and self.camera_ready
            and not self.camera_transitioning
        )
        return {
            "camera_active": camera_service_active,
            "camera_ready": camera_ready,
            "camera_starting": bool(self.camera_expected and self.camera_transitioning),
            "camera_expected": self.camera_expected,
            "camera_state": self.camera_state,
            "imu_active": self.imu_state == "active",
            "imu_state": self.imu_state,
            "error": self.last_error,
        }


class ExposureManager:
    def __init__(self, config: dict, recording: "RecordingManager", services: SensorServices):
        self.config = config
        self.recording = recording
        self.services = services
        self.lock = threading.RLock()
        self.last_error = ""
        self.restarting = False

    @staticmethod
    def _send(name: str, ae_mode: str, exposure_us: int, gain: float) -> dict:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
            client.settimeout(3.0)
            client.connect(EXPOSURE_SOCKET)
            client.sendall(
                f"SET {name} {ae_mode} {exposure_us} {gain:.3f}\n".encode("ascii")
            )
            response = client.recv(4096)
        result = json.loads(response.decode("utf-8"))
        if result.get("status") != "ok":
            raise RuntimeError(result.get("message", "Camera control service rejected the setting"))
        return result

    def set_control(self, ae_mode: str, exposure_us: int, gain: float) -> dict:
        if ae_mode not in {"auto", "manual"}:
            raise RuntimeError("AE mode must be auto or manual")
        exposure_us = int(exposure_us)
        gain = float(gain)
        if exposure_us < EXPOSURE_MIN_US or exposure_us > EXPOSURE_MAX_US:
            raise RuntimeError(
                f"Exposure must be between {EXPOSURE_MIN_US} and {EXPOSURE_MAX_US} us"
            )
        if gain < GAIN_MIN or gain > GAIN_MAX:
            raise RuntimeError(f"Gain must be between {GAIN_MIN:g}x and {GAIN_MAX:g}x")
        with self.recording.lock:
            if self.recording.active_locked():
                raise RuntimeError("Cannot change camera control while recording")
            if self.recording.state in {"starting", "stopping", "finalizing"}:
                raise RuntimeError(f"Cannot change camera control while state is {self.recording.state}")
        if not self.services.snapshot()["camera_ready"]:
            raise RuntimeError("Camera service is off in IMU-only mode")
        with self.lock:
            try:
                self.restarting = True
                self.config["camera_ae_mode"] = ae_mode
                self.config["camera_exposure_us"] = exposure_us
                self.config["camera_gain"] = gain
                save_config(self.config)
                self.apply_all(wait_seconds=4.0)
                self.last_error = ""
            except Exception as exc:
                self.last_error = str(exc)
                raise
            finally:
                self.restarting = False
        return self.snapshot()

    def apply_all(self, wait_seconds: float = 75.0):
        if not self.services.snapshot()["camera_expected"]:
            return
        self.last_error = ""
        deadline = time.monotonic() + wait_seconds
        while True:
            try:
                for name in CAMERAS:
                    self._send(
                        name,
                        str(self.config["camera_ae_mode"]),
                        int(self.config["camera_exposure_us"]),
                        float(self.config["camera_gain"]),
                    )
                self.last_error = ""
                return
            except Exception as exc:
                if time.monotonic() >= deadline:
                    self.last_error = "Camera exposure control is not ready"
                    raise RuntimeError(self.last_error) from exc
                time.sleep(0.25)

    def snapshot(self) -> dict:
        return {
            "ae_mode": self.config["camera_ae_mode"],
            "exposure_us": self.config["camera_exposure_us"],
            "gain": self.config["camera_gain"],
            "exposure_min_us": EXPOSURE_MIN_US,
            "exposure_max_us": EXPOSURE_MAX_US,
            "exposure_step_us": 1,
            "gain_min": GAIN_MIN,
            "gain_max": GAIN_MAX,
            "gain_step": GAIN_STEP,
            "locked": bool(
                self.restarting
                or
                self.recording.active_locked()
                or self.recording.state in {"starting", "stopping", "finalizing"}
            ),
            "restarting": self.restarting,
            "error": self.last_error,
        }

class RecordingManager:
    def __init__(self, config: dict, services: SensorServices, preview: PreviewManager):
        self.config = config
        self.services = services
        self.preview = preview
        self.lock = threading.RLock()
        self.operation_lock = threading.Lock()
        self.process: Optional[subprocess.Popen] = None
        self.bag: Optional[rosbag.Bag] = None
        self.bag_path: Optional[Path] = None
        self.log_file = None
        self.state = "idle"
        self.error = ""
        self.session_dir: Optional[Path] = None
        self.started_monotonic = 0.0
        self.started_iso = ""
        self.stopped_iso = ""
        self.last_report = ""
        self.capture_count = 0
        self.last_capture_at = ""
        self.last_capture_skew_ms = None
        self.last_capture_signature = None

    def active_locked(self) -> bool:
        return bool(
            self.bag is not None
            or (self.process and self.process.poll() is None)
        )

    def active(self) -> bool:
        with self.lock:
            return self.active_locked()

    def is_single_frame_mode(self) -> bool:
        return bool(CAPTURE_MODES[self.selected_mode()].get("single_frame"))

    def _disk(self) -> dict:
        root = Path(self.config["record_root"])
        try:
            usage = shutil.disk_usage(root)
            return {
                "mounted": os.path.ismount("/mnt/sdcard"),
                "free_bytes": usage.free,
                "total_bytes": usage.total,
                "free_gb": round(usage.free / 1e9, 2),
            }
        except OSError as exc:
            return {"mounted": False, "free_bytes": 0, "total_bytes": 0, "free_gb": 0, "error": str(exc)}

    def selected_mode(self) -> str:
        mode = str(self.config.get("capture_mode", DEFAULT_CONFIG["capture_mode"]))
        return mode if mode in CAPTURE_MODES else DEFAULT_CONFIG["capture_mode"]

    def selected_topics(self) -> list[str]:
        return list(CAPTURE_MODES[self.selected_mode()]["topics"])

    def set_mode(self, mode: str) -> dict:
        if mode not in CAPTURE_MODES:
            raise RuntimeError("Unknown capture mode: " + mode)
        with self.operation_lock:
            with self.lock:
                if self.active_locked():
                    raise RuntimeError("Cannot change capture mode while recording")
                if self.state in {"starting", "stopping", "finalizing"}:
                    raise RuntimeError(f"Cannot change capture mode while state is {self.state}")
                self.config["capture_mode"] = mode
                save_config(self.config)
            # Starting/stopping the camera can take tens of seconds. Keep it
            # outside the recording-state lock so status refreshes never block.
            self.services.apply_mode(mode)
            return self.snapshot()

    def preflight(self, topics: list[str]):
        disk = self._disk()
        if not disk.get("mounted"):
            raise RuntimeError("SD card is not mounted at /mnt/sdcard")
        if disk["free_gb"] < float(self.config["minimum_free_gb"]):
            raise RuntimeError(f"SD card free space is only {disk['free_gb']} GB")
        deadline = time.monotonic() + 25.0
        missing = list(topics)
        while missing and time.monotonic() < deadline:
            published = {topic for topic, _ in rospy.get_published_topics()}
            missing = [topic for topic in topics if topic not in published]
            if missing:
                time.sleep(0.25)
        if missing:
            raise RuntimeError("Missing ROS topics: " + ", ".join(missing))

    def start(self, source="web") -> dict:
        with self.operation_lock:
            with self.lock:
                if self.active_locked():
                    return self.snapshot()
                if self.state in {"starting", "stopping", "finalizing"}:
                    return self.snapshot()
                self.state = "starting"
                self.error = ""
            try:
                return self._start_locked(source)
            except Exception as exc:
                with self.lock:
                    process = self.process
                    bag = self.bag
                    self.process = None
                    self.bag = None
                    if self.log_file:
                        self.log_file.close()
                    self.log_file = None
                    self.state = "error"
                    self.error = str(exc)
                if process and process.poll() is None:
                    try:
                        os.killpg(process.pid, signal.SIGINT)
                        process.wait(timeout=10)
                    except Exception:
                        process.kill()
                if bag:
                    try:
                        bag.close()
                    except Exception:
                        pass
                raise

    def _start_locked(self, source: str) -> dict:
            mode = self.selected_mode()
            topics = self.selected_topics()
            self.services.apply_mode(mode)
            if mode != "imu_only" and self.exposure:
                self.exposure.apply_all()
            self.preflight(topics)
            if mode != "imu_only":
                self.services.mark_camera_ready()
            now = datetime.now()
            name = now.strftime(f"{mode}_%Y%m%d_%H%M%S")
            session_dir = Path(self.config["record_root"]) / name
            bags_dir = session_dir / "bags"
            reports_dir = session_dir / "reports"
            bags_dir.mkdir(parents=True, exist_ok=False)
            reports_dir.mkdir(parents=True, exist_ok=True)
            prefix = bags_dir / name
            active_path = Path(str(prefix) + ".bag.active")
            bag_path = Path(str(prefix) + ".bag")
            # Four 1920x1200 JPEG streams can arrive in bursts faster than the
            # SD card flushes them.  The ROS default buffer is only 256 MB;
            # double it to absorb short write stalls without risking OOM on
            # this 2 GB device.
            command = ["rosbag", "record", "--min-space=2G", "--buffsize=512"]
            split_size = int(self.config.get("split_size_mb", 0))
            if split_size > 0:
                command += ["--split", f"--size={split_size}"]
            command += ["-O", str(prefix), *topics]
            if self.is_single_frame_mode():
                command = ["rosbag.Bag", "write-on-trigger", str(active_path)]
            manifest = {
                "session": name,
                "capture_mode": mode,
                "capture_mode_label": CAPTURE_MODES[mode]["label"],
                "source": source,
                "started_at": now.astimezone().isoformat(),
                "topics": topics,
                "command": command,
                "preview_fps": self.config["preview_fps"],
                "camera_control": {
                    "ae_mode": self.config["camera_ae_mode"],
                    "exposure_us": self.config["camera_exposure_us"],
                    "gain": self.config["camera_gain"],
                },
                "recording_strategy": "single_frame" if self.is_single_frame_mode() else "continuous",
                "capture_count": 0,
            }
            (session_dir / "manifest.json").write_text(
                json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            if self.is_single_frame_mode():
                bag = rosbag.Bag(str(active_path), "w")
                with self.lock:
                    self.bag = bag
                    self.bag_path = bag_path
                    self.process = None
                    self.session_dir = session_dir
                    self.started_monotonic = time.monotonic()
                    self.started_iso = now.astimezone().isoformat()
                    self.stopped_iso = ""
                    self.last_report = ""
                    self.capture_count = 0
                    self.last_capture_at = ""
                    self.last_capture_skew_ms = None
                    self.last_capture_signature = None
                    self.state = "recording"
                return self.snapshot()
            log_path = reports_dir / "rosbag_record.log"
            log_file = log_path.open("ab", buffering=0)
            process = subprocess.Popen(
                command,
                stdout=log_file,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
            with self.lock:
                self.process = process
                self.log_file = log_file
                self.session_dir = session_dir
                self.started_monotonic = time.monotonic()
                self.started_iso = now.astimezone().isoformat()
                self.stopped_iso = ""
                self.last_report = ""
            deadline = time.monotonic() + 20.0
            ready = False
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    raise RuntimeError(f"rosbag exited during startup with code {process.returncode}")
                if active_path.exists() or bag_path.exists():
                    ready = True
                    break
                time.sleep(0.2)
            if not ready:
                raise RuntimeError("rosbag did not become ready within 20 seconds")
            with self.lock:
                self.state = "recording"
            return self.snapshot()

    def capture(self, source="web") -> dict:
        with self.operation_lock:
            with self.lock:
                if not self.is_single_frame_mode():
                    raise RuntimeError("Single-frame capture is only available in calibration mode")
                if self.state != "recording" or self.bag is None:
                    raise RuntimeError("Start the calibration session before capturing a frame")
                bag = self.bag
            messages, stamps, skew = self.preview.capture_set()
            signature = tuple(stamps[name] for name in CAMERAS)
            with self.lock:
                if signature == self.last_capture_signature:
                    raise RuntimeError("No new four-camera frame is available yet")
            for name, topic in CAMERAS.items():
                message = messages[name]
                bag.write(topic, message, t=message.header.stamp)
            bag.flush()
            captured_at = datetime.now().astimezone().isoformat()
            with self.lock:
                self.capture_count += 1
                self.last_capture_at = captured_at
                self.last_capture_skew_ms = round(skew * 1000, 3)
                self.last_capture_signature = signature
                session_dir = self.session_dir
                capture_count = self.capture_count
            if session_dir:
                manifest_path = session_dir / "manifest.json"
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                manifest.update({
                    "capture_count": capture_count,
                    "last_capture_at": captured_at,
                    "last_capture_source": source,
                    "last_capture_skew_ms": round(skew * 1000, 3),
                })
                manifest_path.write_text(
                    json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
                )
            return self.snapshot()

    def stop(self, source="web") -> dict:
        with self.operation_lock:
            with self.lock:
                process = self.process
                bag = self.bag
                if not bag and (not process or process.poll() is not None):
                    self.state = "idle" if self.state not in {"error", "finalizing"} else self.state
                    return self.snapshot()
                self.state = "stopping"
            try:
                if bag:
                    bag.close()
                    active_path = Path(str(self.bag_path) + ".active")
                    if active_path.exists() and self.bag_path:
                        os.replace(active_path, self.bag_path)
                else:
                    os.killpg(process.pid, signal.SIGINT)
                    try:
                        process.wait(timeout=30)
                    except subprocess.TimeoutExpired:
                        process.terminate()
                        process.wait(timeout=10)
                if self.log_file:
                    self.log_file.close()
                os.sync()
                stopped_iso = datetime.now().astimezone().isoformat()
                session_dir = self.session_dir
                with self.lock:
                    self.stopped_iso = stopped_iso
                    self.process = None
                    self.bag = None
                    self.log_file = None
                    self.state = "finalizing"
                thread = threading.Thread(
                    target=self._finalize,
                    args=(session_dir, stopped_iso, source),
                    name="bag-finalizer",
                    daemon=True,
                )
                thread.start()
                return self.snapshot()
            except Exception as exc:
                with self.lock:
                    self.state = "error"
                    self.error = str(exc)
                raise

    def _finalize(self, session_dir: Optional[Path], stopped_iso: str, source: str):
        try:
            if not session_dir:
                return
            bags_dir = session_dir / "bags"
            # rosbag may leave its writer child flushing chunks for several
            # seconds after the launcher process exits.  The final rename from
            # .bag.active to .bag is the authoritative completion signal.
            deadline = time.monotonic() + 180.0
            bags = []
            close_complete = False
            while time.monotonic() < deadline:
                active_bags = sorted(bags_dir.glob("*.bag.active"))
                bags = sorted(bags_dir.glob("*.bag"))
                if bags and not active_bags:
                    close_complete = True
                    break
                time.sleep(0.5)
            if not close_complete:
                active_names = [path.name for path in bags_dir.glob("*.bag.active")]
                detail = ", ".join(active_names) if active_names else "none"
                raise RuntimeError(
                    f"rosbag did not finish closing within 180 seconds; active files: {detail}"
                )
            info_parts = []
            checksum_lines = []
            for bag in bags:
                result = subprocess.run(
                    ["rosbag", "info", str(bag)], text=True,
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120
                )
                info_parts.append(f"===== {bag.name} =====\n{result.stdout}")
                digest = hashlib.sha256()
                with bag.open("rb") as file:
                    for block in iter(lambda: file.read(4 * 1024 * 1024), b""):
                        digest.update(block)
                checksum_lines.append(f"{digest.hexdigest()}  bags/{bag.name}")
            reports = session_dir / "reports"
            (reports / "rosbag_info.txt").write_text("\n".join(info_parts), encoding="utf-8")
            (reports / "SHA256SUMS.txt").write_text("\n".join(checksum_lines) + "\n", encoding="utf-8")
            manifest_path = session_dir / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest.update({
                "stopped_at": stopped_iso,
                "stop_source": source,
                "bags": [bag.name for bag in bags],
                "status": "complete",
            })
            manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
            with self.lock:
                self.last_report = str(reports / "rosbag_info.txt")
                self.state = "complete"
        except Exception as exc:
            with self.lock:
                self.state = "error"
                self.error = f"finalize failed: {exc}"

    def shutdown(self):
        with self.lock:
            active = self.active_locked()
        if active:
            self.stop(source="service_shutdown")

    def snapshot(self) -> dict:
        with self.lock:
            process_active = self.active_locked()
            elapsed = time.monotonic() - self.started_monotonic if process_active else 0.0
            session_bytes = 0
            if self.session_dir and self.session_dir.exists():
                try:
                    session_bytes = sum(p.stat().st_size for p in self.session_dir.rglob("*") if p.is_file())
                except OSError:
                    pass
            return {
                "state": self.state,
                "active": process_active,
                "capture_mode": self.selected_mode(),
                "single_frame": self.is_single_frame_mode(),
                "capture_count": self.capture_count,
                "last_capture_at": self.last_capture_at,
                "last_capture_skew_ms": self.last_capture_skew_ms,
                "can_capture": bool(self.is_single_frame_mode() and self.bag is not None and self.state == "recording"),
                "capture_modes": {
                    mode: {
                        "label": spec["label"],
                        "topics": list(spec["topics"]),
                    }
                    for mode, spec in CAPTURE_MODES.items()
                },
                "error": self.error,
                "session_dir": str(self.session_dir) if self.session_dir else "",
                "started_at": self.started_iso,
                "stopped_at": self.stopped_iso,
                "elapsed_s": round(elapsed, 1),
                "session_bytes": session_bytes,
                "last_report": self.last_report,
                "disk": self._disk(),
            }


class KeyMonitor:
    def __init__(self, recording: RecordingManager):
        self.recording = recording
        self.running = threading.Event()
        self.running.set()
        self.device = ""
        self.error = ""
        self.last_event = ""
        self.thread = threading.Thread(target=self._run, name="key-monitor", daemon=True)

    @staticmethod
    def find_gpio_keys() -> Optional[Path]:
        for event in Path("/sys/class/input").glob("event*"):
            try:
                if (event / "device" / "name").read_text().strip() == "gpio-keys":
                    return Path("/dev/input") / event.name
            except OSError:
                continue
        return None

    def start(self):
        self.thread.start()

    def stop(self):
        self.running.clear()

    def snapshot(self) -> dict:
        return {"device": self.device, "error": self.error, "last_event": self.last_event}

    def _run(self):
        while self.running.is_set():
            device = self.find_gpio_keys()
            if not device:
                self.error = "gpio-keys input device not found"
                time.sleep(2)
                continue
            self.device = str(device)
            try:
                with device.open("rb", buffering=0) as stream:
                    self.error = ""
                    while self.running.is_set():
                        payload = stream.read(INPUT_EVENT.size)
                        if len(payload) != INPUT_EVENT.size:
                            break
                        _, _, event_type, code, value = INPUT_EVENT.unpack(payload)
                        if event_type != EV_KEY or value != 1:
                            continue
                        if code == KEY_RECORD:
                            self.last_event = f"KEY_RECORD {datetime.now().isoformat(timespec='seconds')}"
                            try:
                                if self.recording.is_single_frame_mode():
                                    if not self.recording.active():
                                        self.recording.start(source="KEY_RECORD")
                                    self.recording.capture(source="KEY_RECORD")
                                else:
                                    self.recording.start(source="KEY_RECORD")
                            except Exception as exc:
                                self.last_event = f"KEY_RECORD failed: {exc}"
                        elif code == KEY_STOP:
                            self.last_event = f"KEY_STOP {datetime.now().isoformat(timespec='seconds')}"
                            try:
                                self.recording.stop(source="KEY_STOP")
                            except Exception as exc:
                                self.last_event = f"KEY_STOP failed: {exc}"
            except OSError as exc:
                self.error = str(exc)
                time.sleep(2)


class Application:
    def __init__(self):
        self.config = load_config()
        self.services = SensorServices()
        self.preview = PreviewManager(self.config)
        self.imu = ImuMonitor()
        self.recording = RecordingManager(self.config, self.services, self.preview)
        self.exposure = ExposureManager(self.config, self.recording, self.services)
        self.recording.exposure = self.exposure
        self.keys = KeyMonitor(self.recording)
        self.started = datetime.now().astimezone().isoformat()

    def start(self):
        self.services.apply_mode(self.recording.selected_mode())
        self.preview.start()
        self.imu.start()
        self.keys.start()
        if self.recording.selected_mode() != "imu_only":
            self.ensure_camera_ready()

    def wait_for_cameras(self, timeout: float = 25.0):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            states = self.preview.snapshot()
            if all(states[name]["online"] for name in CAMERAS):
                return
            time.sleep(0.25)
        raise RuntimeError("Four-camera service started but image streams are not ready")

    def ensure_camera_ready(self, timeout: float = 25.0):
        try:
            # Image data is the real readiness signal. A live roslaunch process
            # alone is insufficient because RKISP initialization can stall.
            self.wait_for_cameras(timeout)
            self.exposure.apply_all(wait_seconds=4.0)
            self.services.mark_camera_ready()
        except Exception as exc:
            self.services.mark_camera_failed(str(exc))
            raise

    def stop(self):
        self.keys.stop()
        self.preview.stop()
        self.recording.shutdown()

    def status(self) -> dict:
        return {
            "service": {"started_at": self.started, "preview_fps": self.preview.fps},
            "battery": battery_status(),
            "recording": self.recording.snapshot(),
            "cameras": self.preview.snapshot(),
            "imu": self.imu.snapshot(),
            "camera_control": self.exposure.snapshot(),
            "sensor_services": self.services.snapshot(),
            "keys": self.keys.snapshot(),
        }


APP: Application


class Handler(BaseHTTPRequestHandler):
    server_version = "UMITools/1.0"

    def log_message(self, fmt, *args):
        rospy.loginfo("HTTP %s - %s", self.address_string(), fmt % args)

    def _send(self, status, body: bytes, content_type: str, cache="no-store"):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, data, status=HTTPStatus.OK):
        self._send(status, json.dumps(data, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/":
            self._send(HTTPStatus.OK, WEB_PATH.read_bytes(), "text/html; charset=utf-8")
            return
        if parsed.path == "/api/status":
            self._json(APP.status())
            return
        if parsed.path.startswith("/api/camera/") and parsed.path.endswith(".jpg"):
            name = parsed.path.rsplit("/", 1)[-1][:-4]
            if name not in CAMERAS:
                self._json({"error": "unknown camera"}, HTTPStatus.NOT_FOUND)
                return
            image = APP.preview.get_image(name)
            if not image:
                self._json({"error": "camera image not ready"}, HTTPStatus.SERVICE_UNAVAILABLE)
                return
            self._send(HTTPStatus.OK, image, "image/jpeg")
            return
        self._json({"error": "not found"}, HTTPStatus.NOT_FOUND)

    def do_POST(self):
        parsed = urlparse(self.path)
        try:
            if parsed.path == "/api/record/start":
                self._json(APP.recording.start(source="web"))
                return
            if parsed.path == "/api/record/stop":
                self._json(APP.recording.stop(source="web"))
                return
            if parsed.path == "/api/record/capture":
                self._json(APP.recording.capture(source="web"))
                return
            if parsed.path == "/api/record/mode":
                length = int(self.headers.get("Content-Length", "0"))
                payload = json.loads(self.rfile.read(length) or b"{}")
                result = APP.recording.set_mode(str(payload.get("mode", "")))
                if APP.recording.selected_mode() != "imu_only":
                    APP.ensure_camera_ready()
                self._json(result)
                return
            if parsed.path == "/api/camera/control":
                length = int(self.headers.get("Content-Length", "0"))
                payload = json.loads(self.rfile.read(length) or b"{}")
                self._json(APP.exposure.set_control(
                    str(payload.get("ae_mode", "")),
                    int(payload.get("exposure_us", 0)),
                    float(payload.get("gain", 0)),
                ))
                return
            if parsed.path == "/api/preview/fps":
                length = int(self.headers.get("Content-Length", "0"))
                payload = json.loads(self.rfile.read(length) or b"{}")
                APP.preview.set_fps(int(payload.get("fps", 3)))
                self._json({"preview_fps": APP.preview.fps})
                return
            self._json({"error": "not found"}, HTTPStatus.NOT_FOUND)
        except Exception as exc:
            self._json({"error": str(exc)}, HTTPStatus.CONFLICT)


def main():
    global APP
    rospy.init_node("umitools_device_service", anonymous=False, disable_signals=True)
    APP = Application()
    APP.start()
    server = ThreadingHTTPServer((APP.config["bind"], int(APP.config["port"])), Handler)
    stopping = threading.Event()

    def shutdown_handler(signum, _frame):
        if stopping.is_set():
            return
        stopping.set()
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, shutdown_handler)
    signal.signal(signal.SIGINT, shutdown_handler)
    rospy.loginfo("UMI Tools listening on http://%s:%s", APP.config["bind"], APP.config["port"])
    try:
        server.serve_forever(poll_interval=0.5)
    finally:
        server.server_close()
        APP.stop()
        rospy.signal_shutdown("service stopped")


if __name__ == "__main__":
    main()
