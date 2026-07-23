#!/usr/bin/env bash
set -euo pipefail

echo "PATH=${PATH}"
echo
echo "command lookup:"
for cmd in kalibr_calibrate_cameras kalibr_calibrate_imu_camera rosbag; do
  printf '%s: ' "$cmd"
  command -v "$cmd" || true
done

echo
echo "candidate executable files:"
find / -maxdepth 6 -type f \( -name kalibr_calibrate_cameras -o -name kalibr_calibrate_imu_camera \) 2>/dev/null | sort | head -50 || true

echo
echo "candidate setup files:"
find / -maxdepth 5 -type f \( -path '*/devel/setup.bash' -o -path '*/install/setup.bash' \) 2>/dev/null | sort | head -50 || true
