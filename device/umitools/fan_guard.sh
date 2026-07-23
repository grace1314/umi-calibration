#!/usr/bin/env bash
set -u

PWM_DIR=/sys/class/hwmon/hwmon9
CONFIG=/opt/umitools/config.json
LOG=/mnt/sdcard/UMIdata/imu_fan_guard.log
LIMIT_MC=62000

log() {
  printf '%s %s\n' "$(date --iso-8601=seconds)" "$*" >> "$LOG"
}

capture_mode() {
  python3 -c 'import json; print(json.load(open("/opt/umitools/config.json"))["capture_mode"])' 2>/dev/null
}

restore_auto() {
  if test -w "$PWM_DIR/pwm1_enable"; then
    echo 1 > "$PWM_DIR/pwm1_enable"
  fi
  log "fan_auto_restored"
}

trap restore_auto EXIT INT TERM HUP

if test ! -w "$PWM_DIR/pwm1_enable"; then
  log "fan_control_unavailable"
  exit 1
fi

if test "$(capture_mode)" != "imu_only"; then
  log "refused capture_mode_not_imu_only"
  exit 2
fi

echo 0 > "$PWM_DIR/pwm1_enable"
log "fan_off thermal_limit_mC=$LIMIT_MC"

sample=0
while true; do
  sleep 5
  if test "$(capture_mode)" != "imu_only"; then
    log "capture_mode_changed"
    exit 0
  fi

  max_temp=0
  for zone in /sys/class/thermal/thermal_zone0 /sys/class/thermal/thermal_zone1 \
              /sys/class/thermal/thermal_zone2 /sys/class/thermal/thermal_zone3 \
              /sys/class/thermal/thermal_zone4 /sys/class/thermal/thermal_zone5; do
    temp=$(cat "$zone/temp" 2>/dev/null || echo 0)
    if test "$temp" -gt "$max_temp"; then
      max_temp=$temp
    fi
  done

  sample=$((sample + 1))
  if test $((sample % 12)) -eq 0; then
    log "heartbeat max_temp_mC=$max_temp pwm=$(cat "$PWM_DIR/pwm1")"
  fi

  if test "$max_temp" -ge "$LIMIT_MC"; then
    log "thermal_limit_reached max_temp_mC=$max_temp"
    exit 3
  fi
done
