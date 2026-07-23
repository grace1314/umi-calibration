#!/usr/bin/env bash
set -euo pipefail

ROOT="${UMI_CAM_IMU_ROOT:-/home/grace/UMIdata_20260721/cam_imu_20260721_205059}"
OUT_DIR="${UMI_IMU_KALIB_OUT:-${ROOT}/imu_joint_fov150_ds_6hz}"
BAG="${UMI_FRONT_STEREO_IMU_BAG:-${ROOT}/processed_fov_only/front_left_right_imu_fov150.bag}"
CAMCHAIN="${UMI_FRONT_STEREO_CAMCHAIN:-${OUT_DIR}/stereo_ds_fov150_camchain_input.yaml}"
IMU="${UMI_IMU_YAML:-${OUT_DIR}/imu_allan_input.yaml}"
TARGET="${UMI_TARGET_YAML:-${OUT_DIR}/aprilgrid_6x6.yaml}"
PREFIX="${UMI_OUTPUT_PREFIX:-joint_fov150_ds_6hz}"
LOCAL_BAG="${OUT_DIR}/${PREFIX}.bag"

mkdir -p "${OUT_DIR}"
ln -sfn "${BAG}" "${LOCAL_BAG}"
(
  cd "${OUT_DIR}"
  kalibr_calibrate_imu_camera \
    --bag "${LOCAL_BAG}" \
    --cam "${CAMCHAIN}" \
    --imu "${IMU}" \
    --target "${TARGET}" \
    --bag-freq 6 \
    --imu-models calibrated \
    --timeoffset-padding 0.2 \
    --max-iter 50 \
    --dont-show-report \
    2>&1 | tee "${PREFIX}.log"
)
