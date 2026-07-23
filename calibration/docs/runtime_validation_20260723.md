# Runtime Validation - 2026-07-23

Validation host:

- WSL Ubuntu 22.04.
- Repository copy: `/home/grace/umi-calibration-work`.
- Kalibr Docker image used for successful tests: `kalibr:filtered-umi`.

## Environment

The plain WSL Python environment has `cv2`, `numpy`, `yaml`, and `PIL`, but does
not have `rosbag` or `cv_bridge`. ROS bag processing and Kalibr commands should
therefore run through:

```bash
UMI_KALIBR_IMAGE=kalibr:filtered-umi \
  bash calibration/scripts/run_in_kalibr_docker.sh <command>
```

The Kalibr executable files in the image are located at:

```text
/catkin_ws/build/kalibr/catkin_generated/installspace/
```

`run_in_kalibr_docker.sh` adds this directory to `PATH`.

## Camera-Only Preprocessing

Command tested:

```bash
python3 calibration/scripts/prepare_camera_bags.py \
  --input-bag /home/grace/UMIdata_20260721/calibration_single_20260721_202054/bags/calibration_single_20260721_202054.bag \
  --mask-root /home/grace/umi_masks/calibration_single_20260721_162033/generated_masks/masks \
  --fov-mask-root /home/grace/umi_masks/calibration_single_20260721_162033/generated_masks/fov_zone_masks \
  --output-root /home/grace/umi-calibration-work/test_outputs/processed_camera \
  --mask-kind aperture
```

Result:

- Complete four-camera groups: 237.
- Generated `front_left_right_aperture.bag`.
- Generated `rear_left_to_left_aperture.bag`.
- Generated `rear_right_to_right_aperture.bag`.
- Generated `front_left_right_fov90.bag`.
- Generated `front_left_right_fov150.bag`.
- Generated `front_left_right_fov180.bag`.

`rosbag info` confirmed each pair bag contains 237 messages per camera topic as
`sensor_msgs/Image`.

## Front Stereo + IMU Preprocessing

Command tested:

```bash
python3 calibration/scripts/prepare_front_stereo_imu_bag.py \
  --input-bag /home/grace/UMIdata_20260721/cam_imu_20260721_205059/bags/cam_imu_20260721_205059.bag \
  --fov-mask-root /home/grace/umi_masks/calibration_single_20260721_162033/generated_masks/fov_zone_masks \
  --fov 150 \
  --output-bag /home/grace/umi-calibration-work/test_outputs/front_left_right_imu_fov150.bag \
  --image-output-root /home/grace/umi-calibration-work/test_outputs/front_left_right_imu_images
```

Result:

- Left images: 2664.
- Right images: 2664.
- IMU messages: 17653.
- Output bag size: about 11.4 GB.
- Topics:
  - `/fisheye/left/image_raw`
  - `/fisheye/right/image_raw`
  - `/imu_data_raw`

## Kalibr Smoke Test

A low-frequency FOV90 DS front-stereo calibration was run on the generated
camera-only output.

Result:

- Kalibr completed successfully.
- Extracted corners from 38/59 left images and 39/59 right images.
- Final used images: 35.
- Baseline translation: about `[-0.09666, 0.00542, -0.00258] m`.
- Baseline length is about 96.8 mm, consistent with prior results.
- Reprojection standard deviations were in the expected smoke-test range.

Known note:

- Kalibr prints GDK warnings in headless Docker. With `--dont-show-report`, the
  calibration still completes and writes YAML/TXT/PDF outputs.

## Full Front Stereo Standard Run

The standard front-stereo script was re-run through the repository Docker
wrapper after fixing environment variable forwarding and Kalibr output paths.

Run root:

```text
/home/grace/umi-calibration-work/runs/front_stereo_full_20260723
```

Completed cases:

- `fov90_ds`
- `fov150_ds_freq02`
- `fov150_kb_freq02`
- `fov150_omni_freq02`
- `fov180_ds_freq005`

Report:

```text
/home/grace/umi-calibration-work/runs/front_stereo_full_20260723/front_stereo_fov_rmse_report.md
```

Summary:

- FOV90 DS passed per-axis gate.
- FOV150 DS passed per-axis gate.
- FOV150 KB/equidistant passed per-axis gate.
- FOV150 Omni passed per-axis gate.
- FOV180 DS passed per-axis gate.
- Baseline remained around 96.5-96.8 mm across runs.

The report was also copied into the repository as:

```text
calibration/results/front_stereo_full_20260723_fov_rmse_report.md
```

## Host Setup Check

`calibration/scripts/setup_ubuntu22.sh` was run on WSL. It confirmed:

- `python3`: available.
- `docker`: available.
- Python modules `cv2`, `numpy`, `yaml`, `PIL`: available.
- Docker image `kalibr:filtered-umi`: available.

It also detected:

- `gcc`: missing on the current WSL host.

Installing `build-essential` with `sudo apt-get` was attempted from the
non-interactive Codex shell, but `sudo apt-get update` did not produce output
and was stopped. Build the native preload in an interactive terminal:

```bash
sudo apt-get update
sudo apt-get install -y build-essential
cd /home/grace/umi-calibration-work/device/umitools/native
bash build_exposure_preload.sh
```
