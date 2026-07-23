#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

CAMERA_BAG="${UMI_CAMERA_ONLY_BAG:-/home/grace/UMIdata_20260721/calibration_single_20260721_202054/bags/calibration_single_20260721_202054.bag}"
MASK_ROOT="${UMI_MASK_ROOT:-/home/grace/umi_masks/calibration_single_20260721_162033/generated_masks/masks}"
FOV_MASK_ROOT="${UMI_FOV_MASK_ROOT:-/home/grace/umi_masks/calibration_single_20260721_162033/generated_masks/fov_zone_masks}"
TARGET_YAML="${UMI_TARGET_YAML:-${REPO_ROOT}/calibration/configs/aprilgrid_6x6.yaml}"
RUN_ROOT="${UMI_RUN_ROOT:-${REPO_ROOT}/runs/front_stereo_$(date +%Y%m%d_%H%M%S)}"
KALIBR_IMAGE="${UMI_KALIBR_IMAGE:-kalibr:filtered-umi}"

mkdir -p "${RUN_ROOT}"

echo "Run root: ${RUN_ROOT}"
echo "Step 1/3: prepare camera bags"
UMI_KALIBR_IMAGE="${KALIBR_IMAGE}" bash "${REPO_ROOT}/calibration/scripts/run_in_kalibr_docker.sh" \
  python3 calibration/scripts/prepare_camera_bags.py \
    --input-bag "${CAMERA_BAG}" \
    --mask-root "${MASK_ROOT}" \
    --fov-mask-root "${FOV_MASK_ROOT}" \
    --output-root "${RUN_ROOT}/processed_camera" \
    --mask-kind aperture

echo "Step 2/3: run front stereo Kalibr model/FOV cases"
UMI_KALIBR_IMAGE="${KALIBR_IMAGE}" \
UMI_CALIB_ROOT="${RUN_ROOT}" \
UMI_PROCESSED_ROOT="${RUN_ROOT}/processed_camera" \
UMI_TARGET_YAML="${TARGET_YAML}" \
UMI_KALIB_OUT_ROOT="${RUN_ROOT}/kalibr_front" \
  bash "${REPO_ROOT}/calibration/scripts/run_in_kalibr_docker.sh" \
    bash calibration/scripts/run_front_stereo_calib.sh

echo "Step 3/3: generate FOV RMSE report"
python3 "${REPO_ROOT}/calibration/scripts/report_fov_rmse.py" \
  --result-root "${RUN_ROOT}/kalibr_front" \
  --fov-mask-root "${FOV_MASK_ROOT}" \
  --out "${RUN_ROOT}/front_stereo_fov_rmse_report.md"

echo "Done. Report: ${RUN_ROOT}/front_stereo_fov_rmse_report.md"
