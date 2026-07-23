#!/usr/bin/env python3
import shutil


def check_import(name):
    try:
        __import__(name)
        return "ok"
    except Exception as exc:
        return f"missing: {str(exc).splitlines()[0]}"


def main():
    for cmd in ["rosbag", "kalibr_calibrate_cameras", "kalibr_calibrate_imu_camera"]:
        print(f"{cmd}: {shutil.which(cmd) or 'missing'}")
    for module in ["rosbag", "cv_bridge", "cv2", "numpy", "yaml"]:
        print(f"{module}: {check_import(module)}")


if __name__ == "__main__":
    main()
