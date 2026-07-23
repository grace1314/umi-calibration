#!/usr/bin/env bash
set -euo pipefail

IMAGE="${UMI_KALIBR_IMAGE:-kalibr:filtered-umi}"
OUT="${1:-kalibr_filtered_umi.tar}"

docker image inspect "${IMAGE}" >/dev/null
docker save "${IMAGE}" -o "${OUT}"
echo "Saved ${IMAGE} to ${OUT}"
