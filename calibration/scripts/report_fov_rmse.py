#!/usr/bin/env python3
import argparse
import math
import re
from pathlib import Path

import cv2


RESULT_RE = re.compile(
    r"cam(?P<cam>\d+).*?reprojection error:\s*\[[^\]]+\]\s*\+-\s*\[(?P<x>[-+0-9.eE]+),\s*(?P<y>[-+0-9.eE]+)\]",
    re.S,
)


def parse_fov(path):
    match = re.search(r"fov(?P<fov>90|150|180)", str(path))
    return int(match.group("fov")) if match else None


def parse_model(path):
    text = str(path).lower()
    if "kb" in text or "equi" in text:
        return "KB/equidistant"
    if "omni" in text:
        return "Omni"
    if "ds" in text:
        return "DS"
    return "unknown"


def parse_results(path):
    text = Path(path).read_text(errors="ignore")
    rows = []
    for match in RESULT_RE.finditer(text):
        cam = f"cam{match.group('cam')}"
        sx = float(match.group("x"))
        sy = float(match.group("y"))
        radial = math.sqrt(sx * sx + sy * sy)
        rows.append({"cam": cam, "sx": sx, "sy": sy, "radial": radial})
    return rows


def mask_area(mask_root, cam_name, fov):
    path = Path(mask_root) / f"{cam_name}_fov{fov}_mask.png"
    mask = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    if mask is None:
        return None
    return int((mask > 0).sum())


def weighted_ring(outer_area, outer_val, inner_area, inner_val):
    denom = outer_area - inner_area
    if denom <= 0:
        return None
    value = (outer_area * outer_val * outer_val - inner_area * inner_val * inner_val) / denom
    return math.sqrt(max(value, 0.0))


def fmt(value):
    if value is None:
        return "n/a"
    return f"{value:.4f}"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--result-root", required=True)
    parser.add_argument("--fov-mask-root", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    result_root = Path(args.result_root)
    result_files = sorted(result_root.rglob("*results-cam.txt"))

    records = []
    for path in result_files:
        fov = parse_fov(path)
        if fov is None:
            continue
        model = parse_model(path)
        for row in parse_results(path):
            row.update({"fov": fov, "model": model, "path": path})
            records.append(row)

    lines = ["# FOV RMSE Report", ""]
    lines.append(f"Result root: `{result_root}`")
    lines.append("")
    lines.append("## Cumulative FOV Results")
    lines.append("")
    lines.append("| Model | FOV | Camera | x std px | y std px | radial std px | Gate check |")
    lines.append("|---|---:|---|---:|---:|---:|---|")

    gates = {90: 0.3, 150: 0.5, 180: 0.8}
    for row in records:
        gate = gates[row["fov"]]
        axis_pass = row["sx"] < gate and row["sy"] < gate
        gate_text = "pass(axis)" if axis_pass else "review"
        lines.append(
            f"| {row['model']} | {row['fov']} | {row['cam']} | {row['sx']:.4f} | {row['sy']:.4f} | {row['radial']:.4f} | {gate_text} |"
        )

    lines.append("")
    lines.append("## Area-Weighted Ring Estimate")
    lines.append("")
    lines.append(
        "Ring values are estimated from cumulative FOV runs using FOV mask valid-pixel area as weights. "
        "This is useful for acceptance tracking; strict observation-level ring RMSE requires exporting per-corner residuals from Kalibr."
    )
    lines.append("")
    lines.append("| Model | Ring | Camera | x std px | y std px | radial std px |")
    lines.append("|---|---|---|---:|---:|---:|")

    # Current front-stereo topic order: cam0=left, cam1=right.
    cam_to_mask = {"cam0": "left", "cam1": "right"}
    by_key = {(r["model"], r["fov"], r["cam"]): r for r in records}
    for model in sorted({r["model"] for r in records}):
        for cam in ["cam0", "cam1"]:
            mask_cam = cam_to_mask.get(cam)
            if not mask_cam:
                continue
            for inner, outer, label in [(90, 150, "90-150"), (150, 180, "150-180")]:
                inner_row = by_key.get((model, inner, cam))
                outer_row = by_key.get((model, outer, cam))
                if not inner_row or not outer_row:
                    continue
                inner_area = mask_area(args.fov_mask_root, mask_cam, inner)
                outer_area = mask_area(args.fov_mask_root, mask_cam, outer)
                if not inner_area or not outer_area:
                    continue
                sx = weighted_ring(outer_area, outer_row["sx"], inner_area, inner_row["sx"])
                sy = weighted_ring(outer_area, outer_row["sy"], inner_area, inner_row["sy"])
                radial = math.sqrt((sx or 0) ** 2 + (sy or 0) ** 2) if sx is not None and sy is not None else None
                lines.append(f"| {model} | {label} | {cam} | {fmt(sx)} | {fmt(sy)} | {fmt(radial)} |")

    lines.append("")
    lines.append("## Notes")
    lines.append("")
    lines.append("- `x std px` and `y std px` are parsed from Kalibr `reprojection error ... +- [x, y]`.")
    lines.append("- `radial std px = sqrt(x_std^2 + y_std^2)` and is reported for visibility, while current gates are tracked on per-axis pixel std unless otherwise specified.")
    lines.append("- DS is the primary model for acceptance; KB/equidistant is kept for downstream compatibility checks.")

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(out_path)


if __name__ == "__main__":
    main()
