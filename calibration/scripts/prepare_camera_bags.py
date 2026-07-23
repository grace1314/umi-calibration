#!/usr/bin/env python3
import argparse
import csv
from pathlib import Path

import cv2
import numpy as np
import rosbag
from cv_bridge import CvBridge


TOPICS_IN = {
    "left": "/fisheye/left/image_raw/compressed",
    "right": "/fisheye/right/image_raw/compressed",
    "bleft": "/fisheye/bleft/image_raw/compressed",
    "bright": "/fisheye/bright/image_raw/compressed",
}
TOPICS_OUT = {
    "left": "/fisheye/left/image_raw",
    "right": "/fisheye/right/image_raw",
    "bleft": "/fisheye/bleft/image_raw",
    "bright": "/fisheye/bright/image_raw",
}
PAIRS = {
    "front_left_right": ("left", "right"),
    "rear_left_to_left": ("bleft", "left"),
    "rear_right_to_right": ("bright", "right"),
}


def decode_compressed(msg):
    data = np.frombuffer(msg.data, dtype=np.uint8)
    image = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if image is None:
        raise RuntimeError("failed to decode compressed image")
    return image


def read_mask(mask_path, shape):
    mask = cv2.imread(str(mask_path), cv2.IMREAD_GRAYSCALE)
    if mask is None:
        raise FileNotFoundError(mask_path)
    if mask.shape != shape[:2]:
        mask = cv2.resize(mask, (shape[1], shape[0]), interpolation=cv2.INTER_NEAREST)
    return mask


def apply_mask(image, mask, outside_value=255):
    out = image.copy()
    out[mask == 0] = outside_value
    return out


def image_msg(bridge, bgr, stamp, frame_id):
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    msg = bridge.cv2_to_imgmsg(gray, encoding="mono8")
    msg.header.stamp = stamp
    msg.header.frame_id = frame_id
    return msg


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-bag", required=True)
    parser.add_argument("--mask-root")
    parser.add_argument("--fov-mask-root", required=True)
    parser.add_argument("--output-root", required=True)
    parser.add_argument("--mask-kind", choices=["aperture", "conservative"], default="aperture")
    parser.add_argument(
        "--fov-only",
        action="store_true",
        help="Only export/use pure circular FOV masks; do not create aperture/conservative masked bags.",
    )
    args = parser.parse_args()

    input_bag = Path(args.input_bag)
    mask_root = Path(args.mask_root) if args.mask_root else None
    fov_mask_root = Path(args.fov_mask_root)
    out_root = Path(args.output_root)
    image_root = out_root / "images"
    bag_root = out_root / "bags"
    bag_root.mkdir(parents=True, exist_ok=True)
    image_root.mkdir(parents=True, exist_ok=True)

    frames = {}
    with rosbag.Bag(str(input_bag), "r") as bag:
        for topic, msg, _ in bag.read_messages(topics=list(TOPICS_IN.values())):
            cam = next(k for k, v in TOPICS_IN.items() if v == topic)
            frames.setdefault(msg.header.stamp.to_nsec(), {})[cam] = msg

    complete_stamps = [stamp for stamp, cams in sorted(frames.items()) if all(cam in cams for cam in TOPICS_IN)]
    if not complete_stamps:
        raise RuntimeError("no complete four-camera frame groups")

    first = decode_compressed(frames[complete_stamps[0]]["left"])
    masks = {}
    if not args.fov_only:
        if mask_root is None:
            raise RuntimeError("--mask-root is required unless --fov-only is set")
        for cam in TOPICS_IN:
            suffix = "_mask_aperture.png" if args.mask_kind == "aperture" else "_mask.png"
            masks[cam] = read_mask(mask_root / f"{cam}{suffix}", first.shape)

    fov_masks = {}
    for cam in TOPICS_IN:
        fov_masks[cam] = {}
        for fov in (90, 150, 180):
            path = fov_mask_root / f"{cam}_fov{fov}_mask.png"
            fov_masks[cam][fov] = read_mask(path, first.shape)

    bridge = CvBridge()
    pair_bags = {}
    zone_bags = {}
    try:
        if not args.fov_only:
            for pair_name in PAIRS:
                pair_bags[pair_name] = rosbag.Bag(str(bag_root / f"{pair_name}_{args.mask_kind}.bag"), "w")
        for fov in (90, 150, 180):
            zone_bags[fov] = rosbag.Bag(str(bag_root / f"front_left_right_fov{fov}.bag"), "w")

        index_path = out_root / "frame_index.csv"
        with open(index_path, "w", newline="") as csvfile:
            writer = csv.writer(csvfile)
            writer.writerow(["idx", "stamp_ns", "stamp_sec", "camera", "original_png", "masked_png"])

            for idx, stamp_ns in enumerate(complete_stamps):
                decoded = {}
                masked = {}
                stamp = frames[stamp_ns]["left"].header.stamp
                for cam, msg in frames[stamp_ns].items():
                    decoded[cam] = decode_compressed(msg)
                    if not args.fov_only:
                        masked[cam] = apply_mask(decoded[cam], masks[cam])

                    cam_original = image_root / "original" / cam
                    cam_original.mkdir(parents=True, exist_ok=True)
                    stamp_name = f"{idx:04d}_{msg.header.stamp.secs}_{msg.header.stamp.nsecs:09d}.png"
                    original_path = cam_original / stamp_name
                    cv2.imwrite(str(original_path), decoded[cam])
                    masked_path = ""
                    if not args.fov_only:
                        cam_masked = image_root / args.mask_kind / cam
                        cam_masked.mkdir(parents=True, exist_ok=True)
                        masked_path = cam_masked / stamp_name
                        cv2.imwrite(str(masked_path), masked[cam])
                    writer.writerow([idx, stamp_ns, f"{msg.header.stamp.to_sec():.9f}", cam, original_path, masked_path])

                if not args.fov_only:
                    for pair_name, cams in PAIRS.items():
                        for cam in cams:
                            pair_bags[pair_name].write(
                                TOPICS_OUT[cam],
                                image_msg(bridge, masked[cam], frames[stamp_ns][cam].header.stamp, f"fisheye_{cam}"),
                                frames[stamp_ns][cam].header.stamp,
                            )

                for fov in (90, 150, 180):
                    for cam in ("left", "right"):
                        fov_image = apply_mask(decoded[cam], fov_masks[cam][fov])
                        fov_dir = image_root / f"fov{fov}" / cam
                        fov_dir.mkdir(parents=True, exist_ok=True)
                        cv2.imwrite(str(fov_dir / stamp_name), fov_image)
                        zone_bags[fov].write(
                            TOPICS_OUT[cam],
                            image_msg(bridge, fov_image, frames[stamp_ns][cam].header.stamp, f"fisheye_{cam}"),
                            frames[stamp_ns][cam].header.stamp,
                        )
    finally:
        for bag in pair_bags.values():
            bag.close()
        for bag in zone_bags.values():
            bag.close()

    with open(out_root / "prepare_summary.txt", "w") as f:
        f.write(f"input_bag: {input_bag}\n")
        f.write(f"complete_groups: {len(complete_stamps)}\n")
        f.write(f"fov_only: {args.fov_only}\n")
        if not args.fov_only:
            f.write(f"mask_kind: {args.mask_kind}\n")
            for pair_name in PAIRS:
                f.write(f"{pair_name}: {bag_root / f'{pair_name}_{args.mask_kind}.bag'}\n")
        for fov in (90, 150, 180):
            f.write(f"front_left_right_fov{fov}: {bag_root / f'front_left_right_fov{fov}.bag'}\n")
            f.write(f"front_left_right_fov{fov}_images: {image_root / f'fov{fov}'}\n")
    print((out_root / "prepare_summary.txt").read_text())


if __name__ == "__main__":
    main()
