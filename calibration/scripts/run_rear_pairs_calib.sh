#!/usr/bin/env bash
set -euo pipefail

ROOT="${UMI_CALIB_ROOT:-/home/grace/UMIdata_20260721/calibration_single_20260721_202054}"
TARGET="${UMI_TARGET_YAML:-${ROOT}/processed/aprilgrid_6x6.yaml}"
PROCESSED="${UMI_PROCESSED_ROOT:-${ROOT}/processed}"
OUT_ROOT="${UMI_KALIB_OUT_ROOT:-${ROOT}/kalibr_rear_pairs}"
MODEL="${UMI_CAMERA_MODEL:-ds-none}"
FREQ="${UMI_BAG_FREQ:-0.2}"

mkdir -p "${OUT_ROOT}"

run_pair() {
  local name="$1"
  local bag="$2"
  local topic0="$3"
  local topic1="$4"
  local out_dir="${OUT_ROOT}/${name}"
  local local_bag="${out_dir}/${name}.bag"

  mkdir -p "${out_dir}"
  ln -sfn "${bag}" "${local_bag}"
  (
    cd "${out_dir}"
    kalibr_calibrate_cameras \
      --bag "${local_bag}" \
      --topics "${topic0}" "${topic1}" \
      --models "${MODEL}" "${MODEL}" \
      --target "${TARGET}" \
      --bag-freq "${FREQ}" \
      --dont-show-report \
      2>&1 | tee "${name}-run.log"
  )
}

run_pair "c1_c2_bleft_left" \
  "${PROCESSED}/bags/rear_left_to_left_aperture.bag" \
  /fisheye/bleft/image_raw /fisheye/left/image_raw

run_pair "c3_c4_right_bright" \
  "${PROCESSED}/bags/rear_right_to_right_aperture.bag" \
  /fisheye/right/image_raw /fisheye/bright/image_raw
