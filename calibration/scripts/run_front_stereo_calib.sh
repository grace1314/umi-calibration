#!/usr/bin/env bash
set -euo pipefail

ROOT="${UMI_CALIB_ROOT:-/home/grace/UMIdata_20260721/calibration_single_20260721_202054}"
TARGET="${UMI_TARGET_YAML:-${ROOT}/processed_fov_only/aprilgrid_6x6.yaml}"
PROCESSED="${UMI_PROCESSED_ROOT:-${ROOT}/processed_fov_only}"
OUT_ROOT="${UMI_KALIB_OUT_ROOT:-${ROOT}/kalibr_front}"

mkdir -p "${OUT_ROOT}"

run_case() {
  local name="$1"
  local bag="$2"
  local models="$3"
  local freq="$4"
  local out_dir="${OUT_ROOT}/${name}"
  local local_bag="${out_dir}/${name}.bag"

  mkdir -p "${out_dir}"
  ln -sfn "${bag}" "${local_bag}"
  (
    cd "${out_dir}"
    kalibr_calibrate_cameras \
      --bag "${local_bag}" \
      --topics /fisheye/left/image_raw /fisheye/right/image_raw \
      --models ${models} \
      --target "${TARGET}" \
      --bag-freq "${freq}" \
      --dont-show-report \
      2>&1 | tee "${name}-run.log"
  )
}

run_case "fov90_ds" "${PROCESSED}/bags/front_left_right_fov90.bag" "ds-none ds-none" "1"
run_case "fov150_ds_freq02" "${PROCESSED}/bags/front_left_right_fov150.bag" "ds-none ds-none" "0.2"
run_case "fov150_kb_freq02" "${PROCESSED}/bags/front_left_right_fov150.bag" "pinhole-equi pinhole-equi" "0.2"
run_case "fov150_omni_freq02" "${PROCESSED}/bags/front_left_right_fov150.bag" "omni-radtan omni-radtan" "0.2"
run_case "fov180_ds_freq005" "${PROCESSED}/bags/front_left_right_fov180.bag" "ds-none ds-none" "0.05"
