#!/usr/bin/env python3
import json
import math
import argparse
from pathlib import Path

import cv2
import numpy as np


CAMERAS = ["left", "right", "bleft", "bright"]
FOVS = [90, 150, 180]

# Yesterday's calibrated center ellipse was about 145 deg horizontally. FOV
# guide masks are circular because fisheye fx and fy should be effectively equal.
BASE_FOV_DEG = 145.0
BASE_CENTER = (960.0, 600.0)
BASE_RX = 748.0
BASE_RY = 456.0


def radius_for_fov(target_fov_deg):
    # The previous measured masks showed that a 468 px radius circle was about
    # 88 deg, while the 748 px ellipse was about 145 deg horizontally. A direct
    # tan(FOV/2) scaling explodes at 180 deg and does not match the measured
    # mask sizes on this fisheye preview, so use the measured mask scale.
    return BASE_RX * target_fov_deg / BASE_FOV_DEG


def fov_mask(shape, fov_deg):
    h, w = shape
    radius = radius_for_fov(fov_deg)
    mask = np.zeros((h, w), dtype=np.uint8)
    center = (int(round(BASE_CENTER[0])), int(round(BASE_CENTER[1])))
    cv2.circle(mask, center, int(round(radius)), 255, -1)
    return mask, radius


def overlay(base_bgr, masks_by_fov):
    colors = {
        90: (0, 255, 255),
        150: (0, 255, 0),
        180: (0, 80, 255),
    }
    out = base_bgr.copy()
    for fov in FOVS:
        contours, _ = cv2.findContours(masks_by_fov[fov], cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(out, contours, -1, colors[fov], 4)
        cv2.putText(out, f"{fov}deg", (24, 42 + 42 * FOVS.index(fov)), cv2.FONT_HERSHEY_SIMPLEX, 1.1, colors[fov], 3, cv2.LINE_AA)
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--generated-mask-root",
        default="/home/grace/umi_masks/calibration_single_20260721_162033/generated_masks",
        help="Root containing masks/ and white_wall_frames/ from generate_fisheye_masks.py.",
    )
    parser.add_argument("--mask-root", help="Override path to camera occlusion/aperture masks.")
    parser.add_argument("--frame-root", help="Override path to preview frames.")
    parser.add_argument("--output-root", help="Override output path for FOV masks.")
    parser.add_argument("--preview-root", help="Override output path for overlay previews.")
    args = parser.parse_args()

    root = Path(args.generated_mask_root)
    mask_root = Path(args.mask_root) if args.mask_root else root / "masks"
    frame_root = Path(args.frame_root) if args.frame_root else root / "white_wall_frames"
    out_root = Path(args.output_root) if args.output_root else root / "fov_zone_masks"
    preview_root = Path(args.preview_root) if args.preview_root else root / "fov_zone_previews"
    out_root.mkdir(parents=True, exist_ok=True)
    preview_root.mkdir(parents=True, exist_ok=True)

    summary = {
        "basis": {
            "base_fov_deg": BASE_FOV_DEG,
            "base_center_xy": BASE_CENTER,
            "base_radius_px": BASE_RX,
            "scaling": "radius = base_radius * target_fov / base_fov",
            "final_mask": "fov circle intersected with each camera aperture/occlusion mask",
        },
        "cameras": {},
    }

    contact_rows = []
    for cam in CAMERAS:
        aperture_path = mask_root / f"{cam}_mask_aperture.png"
        conservative_path = mask_root / f"{cam}_mask.png"
        aperture = cv2.imread(str(aperture_path), cv2.IMREAD_GRAYSCALE)
        if aperture is None:
            raise FileNotFoundError(aperture_path)
        h, w = aperture.shape

        first_frames = sorted((frame_root / cam).glob("*.png"))
        base = cv2.imread(str(first_frames[0])) if first_frames else cv2.cvtColor(aperture, cv2.COLOR_GRAY2BGR)

        cam_info = {"aperture_mask": str(aperture_path), "fov_masks": {}}
        overlay_masks = {}
        for fov in FOVS:
            circle, radius = fov_mask((h, w), fov)
            final = cv2.bitwise_and(circle, aperture)
            out_path = out_root / f"{cam}_fov{fov}_mask.png"
            cv2.imwrite(str(out_path), final)
            overlay_masks[fov] = final
            cam_info["fov_masks"][str(fov)] = {
                "path": str(out_path),
                "circle_radius_px": radius,
                "valid_ratio": float(np.count_nonzero(final)) / float(h * w),
            }

        # Also provide a conservative variant for actual Kalibr preprocessing if
        # the aperture mask keeps too much scene clutter.
        conservative = cv2.imread(str(conservative_path), cv2.IMREAD_GRAYSCALE)
        if conservative is not None:
            cam_info["conservative_fov_masks"] = {}
            for fov in FOVS:
                circle, _ = fov_mask((h, w), fov)
                final = cv2.bitwise_and(circle, conservative)
                out_path = out_root / f"{cam}_fov{fov}_mask_conservative.png"
                cv2.imwrite(str(out_path), final)
                cam_info["conservative_fov_masks"][str(fov)] = {
                    "path": str(out_path),
                    "valid_ratio": float(np.count_nonzero(final)) / float(h * w),
                }

        prev = overlay(base, overlay_masks)
        cv2.imwrite(str(preview_root / f"{cam}_fov_zones_overlay.png"), prev)
        small = cv2.resize(prev, (480, 300), interpolation=cv2.INTER_AREA)
        contact_rows.append(small)
        summary["cameras"][cam] = cam_info

    if contact_rows:
        contact = np.hstack(contact_rows)
        cv2.imwrite(str(preview_root / "all_fov_zones_contact_sheet.png"), contact)

    with open(out_root / "fov_zone_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
