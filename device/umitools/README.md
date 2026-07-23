# UMI Tools Device Service

`umitools` is the hardware-side data collection service for the RK3576 UMI
device with four fisheye cameras and a BMI270 IMU.

## Main Functions

- Web UI at `http://<device-ip>:8080`.
- Four-camera low-FPS preview.
- Capture modes:
  - `camera_only`
  - `imu_only`
  - `cam_imu`
  - `calibration_single`
- Web and physical-key capture controls.
- Manual/automatic camera exposure mode switching.
- Unified manual exposure and gain control for the four cameras.
- Single-frame synchronized four-camera capture for calibration.
- Continuous camera/IMU recording for camera-IMU calibration.
- Recording manifests, rosbag info, and SHA256 summaries after capture.

## Files

```text
backend/main.py
  Runs the HTTP service, preview, mode control, rosbag capture orchestration,
  physical-key handling, and post-capture summaries.

frontend/index.html
  Browser control panel for preview, mode selection, exposure/gain settings,
  and capture buttons.

config.json
  Runtime service configuration. The current defaults use `cam_imu`, manual
  exposure, 6000 us exposure, and 2.0x gain.

camera.launch / imu.launch / umitools.launch
  ROS launch entry points for camera and IMU services.

packaging/
  Device installation files, including systemd units and launch files.

native/
  Exposure preload shim used by the current hardware setup. Build the shared
  object on the device with `bash native/build_exposure_preload.sh`.

device_snapshot_20260722/
  Minimal files copied from the current device/WSL hardware snapshot for
  traceability.
```

## Install On Device

Copy `device/umitools` to `/opt/umitools` on the device, then run:

```bash
sudo bash /opt/umitools/packaging/install_device.sh
```

Python runtime dependencies are mostly provided by ROS. The web preview path
also requires Pillow:

```bash
python3 -m pip install -r /opt/umitools/requirements.txt
```

Build the native exposure preload shared object on the target device or on an
Ubuntu environment with `gcc`:

```bash
sudo apt-get update
sudo apt-get install -y build-essential
cd /opt/umitools
bash native/build_exposure_preload.sh
```

The build generates:

```text
/opt/umitools/native/libumitools_exposure.so
```

The `.so` file is intentionally not committed to Git because it is a
platform-specific build artifact.

Check services:

```bash
systemctl status umitools-sensors umitools --no-pager
journalctl -u umitools -f
```

## Data Path

Captured data is written to:

```text
/mnt/sdcard/UMIdata/<capture_mode>_<timestamp>/bags/
```

Copy the resulting dataset to WSL, then process it with the offline calibration
workflow in `calibration/`.
