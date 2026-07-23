#!/usr/bin/env python3
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
import rosbag


CAMERAS = {
    "left": "/fisheye/left/image_raw/compressed",
    "right": "/fisheye/right/image_raw/compressed",
    "bleft": "/fisheye/bleft/image_raw/compressed",
    "bright": "/fisheye/bright/image_raw/compressed",
}


def decode_compressed(msg):
    data = np.frombuffer(msg.data, dtype=np.uint8)
    image = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if image is None:
        raise RuntimeError("failed to decode compressed image")
    return image


def largest_components(mask, min_area_ratio=0.002):
    n, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    if n <= 1:
        return mask
    h, w = mask.shape
    min_area = h * w * min_area_ratio
    out = np.zeros_like(mask)
    for idx in range(1, n):
        area = stats[idx, cv2.CC_STAT_AREA]
        if area >= min_area:
            out[labels == idx] = 255
    return out


def make_mask(frames):
    stack = np.stack([cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) for frame in frames], axis=0)
    median_gray = np.median(stack, axis=0).astype(np.uint8)
    blur = cv2.GaussianBlur(median_gray, (11, 11), 0)

    otsu, _ = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    threshold = max(18, min(180, int(otsu * 0.75)))
    _, mask = cv2.threshold(blur, threshold, 255, cv2.THRESH_BINARY)

    h, w = mask.shape
    open_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
    close_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (25, 25))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, open_kernel)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, close_kernel)
    mask = largest_components(mask)

    # Stay slightly inside the optical/occlusion boundary. This avoids using
    # high-contrast housing edges during AprilGrid detection.
    erode_px = max(8, min(h, w) // 120)
    erode_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (erode_px * 2 + 1, erode_px * 2 + 1))
    safe_mask = cv2.erode(mask, erode_kernel, iterations=1)
    return median_gray, mask, safe_mask, threshold


def make_aperture_mask(frames):
    median = np.median(np.stack(frames, axis=0), axis=0).astype(np.uint8)
    gray = cv2.cvtColor(median, cv2.COLOR_BGR2GRAY)
    hsv = cv2.cvtColor(median, cv2.COLOR_BGR2HSV)
    hue, sat, val = cv2.split(hsv)

    # Broad optical mask: keep visible image content, reject dark housing/ring.
    mask = ((gray > 28) & (val > 35)).astype(np.uint8) * 255

    # A common fixture/cover in the current captures is strongly red. Treat it
    # as structure rather than useful scene if it appears in the white-wall set.
    red_like = (((hue < 12) | (hue > 168)) & (sat > 70) & (val > 50))
    mask[red_like] = 0

    open_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
    close_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (21, 21))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, open_kernel)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, close_kernel)
    mask = largest_components(mask, min_area_ratio=0.001)

    h, w = mask.shape
    erode_px = max(6, min(h, w) // 160)
    erode_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (erode_px * 2 + 1, erode_px * 2 + 1))
    safe_mask = cv2.erode(mask, erode_kernel, iterations=1)
    return safe_mask


def overlay_mask(image, mask):
    overlay = image.copy()
    invalid = mask == 0
    overlay[invalid] = (0.35 * overlay[invalid] + 0.65 * np.array([0, 0, 255])).astype(np.uint8)
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(overlay, contours, -1, (0, 255, 0), 3)
    return overlay


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bag", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    out_root = Path(args.out)
    image_root = out_root / "white_wall_frames"
    mask_root = out_root / "masks"
    preview_root = out_root / "previews"
    for root in (image_root, mask_root, preview_root):
        root.mkdir(parents=True, exist_ok=True)

    frames = {name: [] for name in CAMERAS}
    stamps = {name: [] for name in CAMERAS}

    with rosbag.Bag(args.bag, "r") as bag:
        for topic, msg, _ in bag.read_messages(topics=list(CAMERAS.values())):
            name = next(cam for cam, cam_topic in CAMERAS.items() if cam_topic == topic)
            image = decode_compressed(msg)
            frames[name].append(image)
            stamps[name].append(f"{msg.header.stamp.secs}_{msg.header.stamp.nsecs:09d}")

    summary = {
        "input_bag": args.bag,
        "cameras": {},
        "mask_convention": "255=valid image region, 0=masked invalid/occluded region",
    }

    contact_rows = []
    for name in CAMERAS:
        cam_dir = image_root / name
        cam_dir.mkdir(parents=True, exist_ok=True)
        if not frames[name]:
            summary["cameras"][name] = {"frames": 0, "error": "no frames"}
            continue

        for idx, (stamp, frame) in enumerate(zip(stamps[name], frames[name])):
            cv2.imwrite(str(cam_dir / f"{idx:04d}_{stamp}.png"), frame)

        median_gray, raw_mask, safe_mask, threshold = make_mask(frames[name])
        aperture_mask = make_aperture_mask(frames[name])
        first = frames[name][0]
        cv2.imwrite(str(mask_root / f"{name}_median_gray.png"), median_gray)
        cv2.imwrite(str(mask_root / f"{name}_mask_raw.png"), raw_mask)
        cv2.imwrite(str(mask_root / f"{name}_mask.png"), safe_mask)
        cv2.imwrite(str(mask_root / f"{name}_mask_aperture.png"), aperture_mask)
        cv2.imwrite(str(preview_root / f"{name}_mask_overlay.png"), overlay_mask(first, safe_mask))
        cv2.imwrite(str(preview_root / f"{name}_mask_aperture_overlay.png"), overlay_mask(first, aperture_mask))

        ys, xs = np.where(safe_mask > 0)
        h, w = safe_mask.shape
        valid_ratio = float(np.count_nonzero(safe_mask)) / float(h * w)
        if len(xs):
            bbox = [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())]
        else:
            bbox = []
        summary["cameras"][name] = {
            "topic": CAMERAS[name],
            "frames": len(frames[name]),
            "resolution": [int(w), int(h)],
            "threshold": int(threshold),
            "valid_ratio": valid_ratio,
            "valid_bbox_xyxy": bbox,
            "mask": str(mask_root / f"{name}_mask.png"),
            "aperture_mask": str(mask_root / f"{name}_mask_aperture.png"),
            "raw_mask": str(mask_root / f"{name}_mask_raw.png"),
            "preview": str(preview_root / f"{name}_mask_overlay.png"),
            "aperture_preview": str(preview_root / f"{name}_mask_aperture_overlay.png"),
        }

        small = cv2.resize(overlay_mask(first, safe_mask), (480, 300), interpolation=cv2.INTER_AREA)
        cv2.putText(small, name, (16, 34), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 255, 255), 2, cv2.LINE_AA)
        contact_rows.append(small)

    aperture_rows = []
    for name in CAMERAS:
        if not frames[name]:
            continue
        aperture = cv2.imread(str(mask_root / f"{name}_mask_aperture.png"), cv2.IMREAD_GRAYSCALE)
        small = cv2.resize(overlay_mask(frames[name][0], aperture), (480, 300), interpolation=cv2.INTER_AREA)
        cv2.putText(small, name, (16, 34), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 255, 255), 2, cv2.LINE_AA)
        aperture_rows.append(small)

    if contact_rows:
        contact = np.hstack(contact_rows)
        cv2.imwrite(str(preview_root / "all_masks_contact_sheet.png"), contact)
    if aperture_rows:
        contact = np.hstack(aperture_rows)
        cv2.imwrite(str(preview_root / "all_masks_aperture_contact_sheet.png"), contact)

    with open(out_root / "mask_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
