#!/usr/bin/env python3
import argparse
import csv
import shutil
from pathlib import Path

import cv2
import rosbag

from kalibr_common import ConfigReader as cr
import aslam_cv_backend as acvb
from kalibr_camera_calibration.CameraCalibrator import TargetDetector


TOPICS = ["/fisheye/left/image_raw", "/fisheye/right/image_raw"]


def make_detector(target_yaml):
    target_config = cr.CalibrationTargetParameters(str(target_yaml))
    camera = acvb.DoubleSphere.geometry()
    return TargetDetector(target_config, camera).detector


def detect_count(detector, image_path):
    image = cv2.imread(str(image_path), cv2.IMREAD_GRAYSCALE)
    if image is None:
        raise FileNotFoundError(image_path)
    success, obs = detector.findTargetNoTransformation(image)
    if not success:
        return 0
    return int(len(obs.getCornersIdx()))


def grouped_bag_messages(bag_path):
    groups = []
    current = {}
    current_stamp = None
    with rosbag.Bag(str(bag_path), "r") as bag:
        for topic, msg, t in bag.read_messages(topics=TOPICS):
            stamp = msg.header.stamp.to_nsec()
            if current_stamp is None:
                current_stamp = stamp
            if stamp != current_stamp:
                if all(topic in current for topic in TOPICS):
                    groups.append(current)
                current = {}
                current_stamp = stamp
            current[topic] = (msg, t)
        if all(topic in current for topic in TOPICS):
            groups.append(current)
    return groups


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--processed-root", required=True)
    parser.add_argument("--target-yaml", required=True)
    parser.add_argument("--fov", type=int, required=True)
    parser.add_argument("--min-corners", type=int, default=12)
    args = parser.parse_args()

    root = Path(args.processed_root)
    fov = args.fov
    image_root = root / "images" / f"fov{fov}"
    clean_image_root = root / "images" / f"fov{fov}_detclean"
    bag_in = root / "bags" / f"front_left_right_fov{fov}.bag"
    bag_out = root / "bags" / f"front_left_right_fov{fov}_detclean.bag"
    report_path = root / f"fov{fov}_detclean_frame_report.csv"

    left_images = sorted((image_root / "left").glob("*.png"))
    right_images = sorted((image_root / "right").glob("*.png"))
    if len(left_images) != len(right_images):
        raise RuntimeError(f"left/right image count mismatch: {len(left_images)} vs {len(right_images)}")

    detector = make_detector(args.target_yaml)
    rows = []
    keep_indices = []
    for idx, (left_path, right_path) in enumerate(zip(left_images, right_images)):
        left_count = detect_count(detector, left_path)
        right_count = detect_count(detector, right_path)
        keep = left_count >= args.min_corners and right_count >= args.min_corners
        if keep:
            keep_indices.append(idx)
        rows.append([idx, keep, left_count, right_count, left_path.name])

    if clean_image_root.exists():
        shutil.rmtree(clean_image_root)
    for cam, images in [("left", left_images), ("right", right_images)]:
        out_dir = clean_image_root / cam
        out_dir.mkdir(parents=True, exist_ok=True)
        for idx in keep_indices:
            shutil.copy2(images[idx], out_dir / images[idx].name)

    groups = grouped_bag_messages(bag_in)
    if len(groups) != len(left_images):
        raise RuntimeError(f"bag/image count mismatch: {len(groups)} vs {len(left_images)}")
    with rosbag.Bag(str(bag_out), "w") as outbag:
        for idx in keep_indices:
            for topic in TOPICS:
                msg, t = groups[idx][topic]
                outbag.write(topic, msg, t)

    with open(report_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["idx", "keep", "left_corners", "right_corners", "filename"])
        writer.writerows(rows)

    print(f"fov: {fov}")
    print(f"input_frames: {len(left_images)}")
    print(f"kept_frames: {len(keep_indices)}")
    print(f"removed_frames: {len(left_images) - len(keep_indices)}")
    print(f"min_corners_each_camera: {args.min_corners}")
    print(f"clean_bag: {bag_out}")
    print(f"clean_images: {clean_image_root}")
    print(f"report: {report_path}")


if __name__ == "__main__":
    main()
