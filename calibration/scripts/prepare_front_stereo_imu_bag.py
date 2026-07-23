#!/usr/bin/env python3
import argparse
from pathlib import Path

import cv2
import numpy as np
import rosbag
from cv_bridge import CvBridge


CAMERA_IN = {
    "left": "/fisheye/left/image_raw/compressed",
    "right": "/fisheye/right/image_raw/compressed",
}
CAMERA_OUT = {
    "left": "/fisheye/left/image_raw",
    "right": "/fisheye/right/image_raw",
}
IMU_TOPIC = "/imu_data_raw"


def decode_compressed(msg):
    image = cv2.imdecode(np.frombuffer(msg.data, dtype=np.uint8), cv2.IMREAD_COLOR)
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


def to_mono_msg(bridge, bgr, stamp, frame_id):
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    msg = bridge.cv2_to_imgmsg(gray, encoding="mono8")
    msg.header.stamp = stamp
    msg.header.frame_id = frame_id
    return msg


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-bag", required=True)
    parser.add_argument("--fov-mask-root", required=True)
    parser.add_argument("--fov", type=int, default=150)
    parser.add_argument("--output-bag", required=True)
    parser.add_argument("--image-output-root", required=True)
    args = parser.parse_args()

    input_bag = Path(args.input_bag)
    fov_mask_root = Path(args.fov_mask_root)
    output_bag = Path(args.output_bag)
    image_root = Path(args.image_output_root)
    output_bag.parent.mkdir(parents=True, exist_ok=True)
    image_root.mkdir(parents=True, exist_ok=True)

    bridge = CvBridge()
    masks = {}
    image_counts = {cam: 0 for cam in CAMERA_IN}
    imu_count = 0

    topics = list(CAMERA_IN.values()) + [IMU_TOPIC]
    with rosbag.Bag(str(input_bag), "r") as inbag, rosbag.Bag(str(output_bag), "w") as outbag:
        for topic, msg, t in inbag.read_messages(topics=topics):
            if topic == IMU_TOPIC:
                outbag.write(IMU_TOPIC, msg, t)
                imu_count += 1
                continue

            cam = next(k for k, v in CAMERA_IN.items() if v == topic)
            bgr = decode_compressed(msg)
            if cam not in masks:
                masks[cam] = read_mask(fov_mask_root / f"{cam}_fov{args.fov}_mask.png", bgr.shape)
            masked = apply_mask(bgr, masks[cam])
            out_msg = to_mono_msg(bridge, masked, msg.header.stamp, f"fisheye_{cam}")
            # Preserve the original rosbag record time. Kalibr readers can be
            # sensitive to bag time vs. header stamp depending on message type
            # and code path; rewriting image messages at header.stamp changes
            # the original camera/IMU timing relationship.
            outbag.write(CAMERA_OUT[cam], out_msg, t)

            out_dir = image_root / f"fov{args.fov}" / cam
            out_dir.mkdir(parents=True, exist_ok=True)
            idx = image_counts[cam]
            name = f"{idx:06d}_{msg.header.stamp.secs}_{msg.header.stamp.nsecs:09d}.png"
            cv2.imwrite(str(out_dir / name), masked)
            image_counts[cam] += 1

    print(f"input_bag: {input_bag}")
    print(f"output_bag: {output_bag}")
    print(f"fov: {args.fov}")
    print(f"left_images: {image_counts['left']}")
    print(f"right_images: {image_counts['right']}")
    print(f"imu_messages: {imu_count}")
    print(f"image_output_root: {image_root}")


if __name__ == "__main__":
    main()
