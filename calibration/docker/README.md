# Kalibr Docker Environment

The offline calibration scripts are intended to run on Ubuntu 22.04 or WSL
Ubuntu 22.04 by using a ROS Noetic Kalibr Docker image. This avoids installing
ROS Noetic directly on Ubuntu 22.04.

## Required Host Tools

```bash
sudo apt-get update
sudo apt-get install -y docker.io rsync python3-pip python3-opencv python3-yaml build-essential
python3 -m pip install --user Pillow
```

After installing Docker, make sure the current user can run it, or run commands
with `sudo docker`.

## Kalibr Image

The current validated local image is:

```text
kalibr:filtered-umi
```

If your machine uses another compatible Kalibr image, set:

```bash
export UMI_KALIBR_IMAGE=<your-image-name>
```

To move the currently validated image to another machine without a registry:

On the source machine:

```bash
cd /path/to/umi-calibration
bash calibration/docker/export_kalibr_image.sh /tmp/kalibr_filtered_umi.tar
```

Copy `/tmp/kalibr_filtered_umi.tar` to the target machine, then:

```bash
cd /path/to/umi-calibration
bash calibration/docker/import_kalibr_image.sh /path/to/kalibr_filtered_umi.tar
export UMI_KALIBR_IMAGE=kalibr:filtered-umi
```

The wrapper script `calibration/scripts/run_in_kalibr_docker.sh` expects:

- ROS Noetic available at `/opt/ros/noetic`.
- Python modules `rosbag`, `cv_bridge`, `cv2`, `numpy`, `yaml`.
- Kalibr executables available either in `PATH` or at
  `/catkin_ws/build/kalibr/catkin_generated/installspace`.

Check the environment:

```bash
cd /path/to/umi-calibration
UMI_KALIBR_IMAGE=kalibr:filtered-umi \
  bash calibration/scripts/run_in_kalibr_docker.sh \
  python3 calibration/scripts/check_kalibr_env.py
```

Expected output includes:

```text
rosbag: /opt/ros/noetic/bin/rosbag
kalibr_calibrate_cameras: ...
kalibr_calibrate_imu_camera: ...
rosbag: ok
cv_bridge: ok
```

## Building A Kalibr Image

This repository does not yet pin a fully reproducible Kalibr Docker build. If
`kalibr:filtered-umi` is unavailable on a new machine, build or import a ROS
Noetic Kalibr image and set `UMI_KALIBR_IMAGE` accordingly.

Recommended next step for repository hardening: add a pinned Dockerfile or
publish `kalibr:filtered-umi` to an internal registry.
