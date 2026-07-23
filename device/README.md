# Device Services

This directory contains hardware-side services used to collect UMI calibration
datasets. The current active service is `umitools`.

## Layout

```text
device/
  umitools/
    backend/                 # web/API service and capture orchestration
    frontend/                # browser UI for preview and capture controls
    packaging/               # systemd units, ROS launch files, installer
    native/                  # exposure preload shim used on device
    device_snapshot_20260722/# files copied from the current hardware setup
```

The device service writes ROS bags to `/mnt/sdcard/UMIdata`. The offline
calibration workflow under `../calibration` consumes those bags in WSL/Ubuntu.
