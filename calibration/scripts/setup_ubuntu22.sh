#!/usr/bin/env bash
set -euo pipefail

INSTALL_SYSTEM="${INSTALL_SYSTEM:-0}"
KALIBR_IMAGE="${UMI_KALIBR_IMAGE:-kalibr:filtered-umi}"

echo "UMI calibration setup check"
echo "host: $(uname -a)"
echo

need_cmd() {
  local cmd="$1"
  if command -v "$cmd" >/dev/null 2>&1; then
    echo "[ok] ${cmd}: $(command -v "$cmd")"
  else
    echo "[missing] ${cmd}"
    return 1
  fi
}

missing=0
need_cmd python3 || missing=1
need_cmd docker || missing=1

if command -v gcc >/dev/null 2>&1; then
  echo "[ok] gcc: $(command -v gcc)"
else
  echo "[missing] gcc - needed only to build device/umitools/native/libumitools_exposure.so"
fi

echo
python3 - <<'PY'
for name in ["cv2", "numpy", "yaml", "PIL"]:
    try:
        __import__(name)
        print(f"[ok] python module {name}")
    except Exception as exc:
        print(f"[missing] python module {name}: {str(exc).splitlines()[0]}")
PY

echo
if docker image inspect "${KALIBR_IMAGE}" >/dev/null 2>&1; then
  echo "[ok] Docker image ${KALIBR_IMAGE}"
else
  echo "[missing] Docker image ${KALIBR_IMAGE}"
  echo "Build or load a Kalibr ROS Noetic image, or set UMI_KALIBR_IMAGE to an existing image."
  echo "See calibration/docker/README.md."
fi

if [ "${INSTALL_SYSTEM}" = "1" ]; then
  echo
  echo "Installing Ubuntu packages with sudo..."
  sudo apt-get update
  sudo apt-get install -y python3-pip python3-opencv python3-yaml build-essential docker.io rsync
  python3 -m pip install --user Pillow
fi

exit "${missing}"
