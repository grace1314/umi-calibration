#!/usr/bin/env python3
import argparse
import csv
import shutil
from pathlib import Path

import cv2
import numpy as np
import rosbag


TOPICS = ["/fisheye/left/image_raw", "/fisheye/right/image_raw"]


def boundary_dark_score(image_path, mask_path, ring_px=28, dark_threshold=80):
    image = cv2.imread(str(image_path), cv2.IMREAD_GRAYSCALE)
    mask = cv2.imread(str(mask_path), cv2.IMREAD_GRAYSCALE)
    if image is None:
        raise FileNotFoundError(image_path)
    if mask is None:
        raise FileNotFoundError(mask_path)
    if mask.shape != image.shape:
        mask = cv2.resize(mask, (image.shape[1], image.shape[0]), interpolation=cv2.INTER_NEAREST)

    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (ring_px * 2 + 1, ring_px * 2 + 1))
    inner = cv2.erode((mask > 0).astype(np.uint8), kernel)
    ring = ((mask > 0) & (inner == 0))
    dark = (image < dark_threshold) & ring
    return int(np.count_nonzero(dark))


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
    parser.add_argument("--fov-mask-root", required=True)
    parser.add_argument("--fov", type=int, required=True)
    parser.add_argument("--max-boundary-dark", type=int, default=120)
    parser.add_argument("--ring-px", type=int, default=28)
    args = parser.parse_args()

    root = Path(args.processed_root)
    fov = args.fov
    image_root = root / "images" / f"fov{fov}"
    clean_image_root = root / "images" / f"fov{fov}_clean"
    bag_in = root / "bags" / f"front_left_right_fov{fov}.bag"
    bag_out = root / "bags" / f"front_left_right_fov{fov}_clean.bag"
    report_path = root / f"fov{fov}_clean_frame_report.csv"
    mask_root = Path(args.fov_mask_root)

    left_images = sorted((image_root / "left").glob("*.png"))
    right_images = sorted((image_root / "right").glob("*.png"))
    if len(left_images) != len(right_images):
        raise RuntimeError(f"left/right image count mismatch: {len(left_images)} vs {len(right_images)}")

    keep_indices = []
    rows = []
    for idx, (left_path, right_path) in enumerate(zip(left_images, right_images)):
        left_score = boundary_dark_score(
            left_path, mask_root / f"left_fov{fov}_mask.png", args.ring_px
        )
        right_score = boundary_dark_score(
            right_path, mask_root / f"right_fov{fov}_mask.png", args.ring_px
        )
        keep = left_score <= args.max_boundary_dark and right_score <= args.max_boundary_dark
        if keep:
            keep_indices.append(idx)
        rows.append([idx, keep, left_score, right_score, left_path.name])

    clean_image_root.mkdir(parents=True, exist_ok=True)
    for cam, images in [("left", left_images), ("right", right_images)]:
        out_dir = clean_image_root / cam
        if out_dir.exists():
            shutil.rmtree(out_dir)
        out_dir.mkdir(parents=True)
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
        writer.writerow(["idx", "keep", "left_boundary_dark_px", "right_boundary_dark_px", "filename"])
        writer.writerows(rows)

    print(f"fov: {fov}")
    print(f"input_frames: {len(left_images)}")
    print(f"kept_frames: {len(keep_indices)}")
    print(f"removed_frames: {len(left_images) - len(keep_indices)}")
    print(f"max_boundary_dark: {args.max_boundary_dark}")
    print(f"clean_bag: {bag_out}")
    print(f"clean_images: {clean_image_root}")
    print(f"report: {report_path}")


if __name__ == "__main__":
    main()
