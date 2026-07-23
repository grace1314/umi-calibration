# UMI Calibration Module

## Overview

This repository contains calibration tooling and documentation for the UMI
multi-sensor device. The current active workflow is the four-fisheye camera +
IMU calibration pipeline under [`calibration/`](calibration/README.md).

It supports two calibration backends, **Kalibr** and **Basalt**, selectable
depending on the use case.

| Backend | Source | Best for |
|---|---|---|
| **Kalibr** | [ethz-asl/kalibr](https://github.com/ethz-asl/kalibr) | Camera intrinsics, camera extrinsics, camera-IMU extrinsics |
| **Basalt** | [VladyslavUsenko/basalt](https://github.com/VladyslavUsenko/basalt) | Visual-inertial calibration and optimization experiments |

## Structure

```text
umi-calibration/
├── calibration/      # four-fisheye + IMU workflow, scripts, configs, docs
├── device/           # hardware-side UMI tools capture service
├── backends/
│   ├── kalibr/       # submodule: ethz-asl/kalibr
│   └── basalt/       # submodule: VladyslavUsenko/basalt
├── src/              # ROS/C++ package source
├── include/          # headers
└── umi_module/       # Python package
```

## Current Calibration Workflow

The UMI rig uses four fisheye cameras:

| Device ID | Topic name | Role |
|---|---|---|
| c1 | bleft | left-rear |
| c2 | left | front-left main camera |
| c3 | right | front-right main camera |
| c4 | bright | right-rear |

The primary procedure is:

1. Calibrate `c2 + c3` first as the front stereo reference.
2. Fix the front stereo result.
3. Calibrate `c1 + c2` and `c3 + c4` as adjacent rear attachments.
4. Calibrate front stereo + IMU using the accepted front-stereo camchain.
5. Validate by FOV-zone RMSE and physical sanity checks.

Acceptance targets:

| FOV zone | Target |
|---|---:|
| FOV < 90 deg | RMSE < 0.3 px |
| 90-150 deg | RMSE < 0.5 px |
| about 180 deg | RMSE < 0.8 px |

See [`device/umitools/README.md`](device/umitools/README.md) for the hardware
capture service and [`calibration/README.md`](calibration/README.md) for the
offline calibration workflow.

Large downloadable test data and the validated Kalibr Docker image are stored
with Git LFS under [`artifacts/`](artifacts/README.md).

## Getting Started

Clone with submodules:

```bash
git clone --recurse-submodules https://github.com/R-Daneel-Lab/umi-calibration.git
```

Or if already cloned:

```bash
git submodule update --init --recursive
```

Run the calibration workflow from a Kalibr ROS Noetic environment:

```bash
cd umi-calibration
bash calibration/scripts/run_front_stereo_calib.sh
```

## Installation

General package requirements:

- C++17 or later
- Python 3.8+
- ROS
- CMake 3.10+

Kalibr execution should use the pinned ROS Noetic Kalibr environment described
in `calibration/docs/calibration_steps.md`.
