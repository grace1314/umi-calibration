# UMI Four-Fisheye Camera + IMU Calibration

This directory consolidates the UMI calibration workflow for the four-fisheye
camera rig and BMI270 IMU. It is designed around the current WSL Ubuntu 22.04
data layout and the Kalibr ROS Noetic image used in recent experiments.

## Device Naming

The physical camera order is from the wearer perspective:

| Device ID | Topic name | Role |
|---|---|---|
| c1 | bleft | left-rear camera |
| c2 | left | front-left main camera |
| c3 | right | front-right main camera |
| c4 | bright | right-rear camera |

`c2 + c3` is the primary front stereo pair. It has the strongest overlap and is
the reference pair for the full rig.

## Current Dataset Roots

The current working datasets live in WSL:

```text
/home/grace/UMIdata_20260721
  calibration_single_20260721_202054/   # 237 synchronized four-camera groups
  cam_imu_20260721_205059/              # 88 s four-camera + IMU sequence
  cam_imu_20260721_205401/              # 47.6 s room-scene validation sequence

/home/grace/umi_masks/calibration_single_20260721_162033/generated_masks
  masks/                                # occlusion/aperture masks
  fov_zone_masks/                       # 90/150/180 degree FOV masks
```

## Calibration Order

1. Generate or verify fisheye occlusion masks and FOV-zone masks.
2. Prepare camera-only bags from the synchronized four-camera bag.
3. Calibrate `c2 + c3` first with DS, KB/equidistant, and Omni candidates.
4. Select DS 150 deg as the primary front-stereo reference when metrics are
   comparable.
5. Fix the front stereo result as the rig reference.
6. Calibrate `c1 + c2` and `c3 + c4` adjacent pairs for rear-camera attachment.
7. Calibrate front stereo + IMU with the selected front-stereo camchain.
8. Export final DS results and convert to KB only for downstream consumers such
   as sqrtVINS.

## Acceptance Targets

| FOV zone | Target |
|---|---:|
| FOV < 90 deg | RMSE < 0.3 px |
| 90-150 deg | RMSE < 0.5 px |
| about 180 deg | RMSE < 0.8 px |

Report RMSE by FOV zone. Validate pixel metrics on the native DS model first,
then convert to KB if a downstream stack requires it.

## Quick Start

Check the Ubuntu/WSL host first:

```bash
cd /path/to/umi-calibration
bash calibration/scripts/setup_ubuntu22.sh
```

Use `INSTALL_SYSTEM=1` only when you want the script to install host packages
with `sudo apt-get`.

```bash
INSTALL_SYSTEM=1 bash calibration/scripts/setup_ubuntu22.sh
```

Check the Kalibr Docker image:

```bash
UMI_KALIBR_IMAGE=kalibr:filtered-umi \
  bash calibration/scripts/run_in_kalibr_docker.sh \
  python3 calibration/scripts/check_kalibr_env.py
```

Run the one-command front-stereo calibration pipeline:

```bash
UMI_KALIBR_IMAGE=kalibr:filtered-umi \
UMI_CAMERA_ONLY_BAG=/home/grace/UMIdata_20260721/calibration_single_20260721_202054/bags/calibration_single_20260721_202054.bag \
UMI_MASK_ROOT=/home/grace/umi_masks/calibration_single_20260721_162033/generated_masks/masks \
UMI_FOV_MASK_ROOT=/home/grace/umi_masks/calibration_single_20260721_162033/generated_masks/fov_zone_masks \
UMI_RUN_ROOT=/home/grace/umi-calibration-runs/front_stereo_test \
  bash calibration/scripts/run_front_stereo_pipeline.sh
```

The pipeline prepares camera bags, runs the standard front-stereo Kalibr cases,
and writes an FOV cumulative/ring RMSE report.

To run individual commands through Docker:

```bash
bash calibration/scripts/run_in_kalibr_docker.sh \
  rosbag info /path/to/input.bag
```

Use `calibration/scripts/summarize_kalibr_results.py` to produce a compact
Markdown summary from a Kalibr result directory.

See `docs/calibration_steps.md` for the full procedure.

## Detailed Directory Guide

See `docs/project_layout.md` for a file-by-file explanation of this directory.

## Runtime Validation

See `docs/runtime_validation_20260723.md` for the latest WSL/Docker run results
on the 20260721 datasets.
