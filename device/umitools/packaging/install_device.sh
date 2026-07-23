#!/usr/bin/env bash
set -euo pipefail

if [[ ${EUID} -ne 0 ]]; then
  echo "Run as root: sudo bash install_device.sh" >&2
  exit 1
fi

test -f /opt/umitools/backend/main.py
test -f /opt/umitools/frontend/index.html
test -f /opt/umitools/config.json
test -f /opt/umitools/native/exposure_preload.c
test -f /opt/umitools/packaging/configure_iq_route.py

install -d -m 0755 /mnt/sdcard/UMIdata
install -d -m 0755 /opt/umitools/native
gcc -shared -fPIC -O2 -Wall \
  -I/usr/include -I/usr/include/rkaiq \
  -o /opt/umitools/native/libumitools_exposure.so \
  /opt/umitools/native/exposure_preload.c \
  -ldl -lpthread
install -m 0644 /opt/umitools/packaging/camera.launch /opt/umitools/camera.launch
install -m 0644 /opt/umitools/packaging/imu.launch /opt/umitools/imu.launch
install -m 0644 /opt/umitools/packaging/umitools-camera.service /etc/systemd/system/umitools-camera.service
install -m 0644 /opt/umitools/packaging/umitools-imu.service /etc/systemd/system/umitools-imu.service
install -m 0644 /opt/umitools/packaging/umitools.service /etc/systemd/system/umitools.service
chmod 0755 /opt/umitools/backend/main.py
chmod 0755 /opt/umitools/packaging/configure_iq_route.py
/opt/umitools/packaging/configure_iq_route.py

systemctl daemon-reload
systemctl disable --now umitools-sensors.service 2>/dev/null || true
systemctl disable umitools-camera.service 2>/dev/null || true
systemctl enable umitools-imu.service umitools.service
systemctl restart umitools-imu.service
systemctl restart umitools-camera.service
sleep 3
systemctl restart umitools.service

echo "Installed. Open http://$(hostname -I | awk '{print $1}'):8080"
