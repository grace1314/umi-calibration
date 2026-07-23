#!/usr/bin/env bash
set -euo pipefail

IMAGE="${UMI_KALIBR_IMAGE:-kalibr:noetic}"
WORKDIR_IN_CONTAINER="${UMI_DOCKER_WORKDIR:-/workspace/umi-calibration}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"

if [ "$#" -eq 0 ]; then
  echo "usage: $0 <command> [args...]" >&2
  echo "example: $0 bash calibration/scripts/run_front_stereo_calib.sh" >&2
  exit 2
fi

docker run --rm \
  --entrypoint /bin/bash \
  --net=host \
  -v /home/grace:/home/grace \
  -v "${REPO_ROOT}:${WORKDIR_IN_CONTAINER}" \
  -w "${WORKDIR_IN_CONTAINER}" \
  -e WORKSPACE="${WORKDIR_IN_CONTAINER}" \
  -e UMI_CALIB_ROOT="${UMI_CALIB_ROOT:-}" \
  -e UMI_PROCESSED_ROOT="${UMI_PROCESSED_ROOT:-}" \
  -e UMI_TARGET_YAML="${UMI_TARGET_YAML:-}" \
  -e UMI_KALIB_OUT_ROOT="${UMI_KALIB_OUT_ROOT:-}" \
  -e UMI_CAM_IMU_ROOT="${UMI_CAM_IMU_ROOT:-}" \
  -e UMI_IMU_KALIB_OUT="${UMI_IMU_KALIB_OUT:-}" \
  -e UMI_FRONT_STEREO_IMU_BAG="${UMI_FRONT_STEREO_IMU_BAG:-}" \
  -e UMI_FRONT_STEREO_CAMCHAIN="${UMI_FRONT_STEREO_CAMCHAIN:-}" \
  -e UMI_IMU_YAML="${UMI_IMU_YAML:-}" \
  -e UMI_OUTPUT_PREFIX="${UMI_OUTPUT_PREFIX:-}" \
  -e UMI_CAMERA_MODEL="${UMI_CAMERA_MODEL:-}" \
  -e UMI_BAG_FREQ="${UMI_BAG_FREQ:-}" \
  "${IMAGE}" \
  -lc 'source /opt/ros/noetic/setup.bash; source /catkin_ws/devel/setup.bash 2>/dev/null || source /root/catkin_ws/devel/setup.bash 2>/dev/null || true; export PATH="/catkin_ws/build/kalibr/catkin_generated/installspace:${PATH}"; exec "$@"' \
  bash "$@"
