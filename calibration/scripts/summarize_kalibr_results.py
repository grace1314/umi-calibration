#!/usr/bin/env python3
import argparse
import math
import re
from pathlib import Path

import yaml


def load_yaml(path):
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def baseline_from_camchain(path):
    data = load_yaml(path)
    for cam_name, cam in sorted(data.items()):
        transform = cam.get("T_cn_cnm1")
        if transform:
            tx, ty, tz = transform[0][3], transform[1][3], transform[2][3]
            return cam_name, math.sqrt(tx * tx + ty * ty + tz * tz), [tx, ty, tz]
    return None, None, None


def time_shifts_from_imucam(path):
    data = load_yaml(path)
    shifts = {}
    for cam_name, cam in sorted(data.items()):
        if "timeshift_cam_imu" in cam:
            shifts[cam_name] = cam["timeshift_cam_imu"]
    return shifts


def extract_residual_lines(path):
    patterns = [
        re.compile(r"reprojection", re.IGNORECASE),
        re.compile(r"residual", re.IGNORECASE),
        re.compile(r"error", re.IGNORECASE),
    ]
    lines = []
    for line in Path(path).read_text(errors="ignore").splitlines():
        if any(p.search(line) for p in patterns):
            lines.append(line.strip())
    return lines[:40]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--result-root", required=True)
    parser.add_argument("--out", default="kalibr_summary.md")
    args = parser.parse_args()

    root = Path(args.result_root)
    camchains = sorted(root.rglob("*camchain*.yaml"))
    result_txts = sorted(root.rglob("*results*.txt"))

    lines = ["# Kalibr Result Summary", ""]
    lines.append(f"Result root: `{root}`")
    lines.append("")

    if camchains:
        lines.append("## Camera Chains")
        for path in camchains:
            cam_name, baseline, vector = baseline_from_camchain(path)
            lines.append(f"- `{path}`")
            if baseline is not None:
                lines.append(f"  - baseline from previous camera to `{cam_name}`: `{baseline:.6f} m`, vector `{vector}`")
            shifts = time_shifts_from_imucam(path)
            for cam, shift in shifts.items():
                lines.append(f"  - `{cam}` timeshift_cam_imu: `{shift} s`")
        lines.append("")

    if result_txts:
        lines.append("## Result Text Signals")
        for path in result_txts:
            lines.append(f"### {path.name}")
            extracted = extract_residual_lines(path)
            if extracted:
                lines.extend(f"- {line}" for line in extracted)
            else:
                lines.append("- No residual/error lines matched.")
            lines.append("")

    out = Path(args.out)
    out_path = out if out.is_absolute() else root / out
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(out_path)


if __name__ == "__main__":
    main()
