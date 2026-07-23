# FOV RMSE Report

Result root: `runs/front_stereo_full_20260723/kalibr_front`

## Cumulative FOV Results

| Model | FOV | Camera | x std px | y std px | radial std px | Gate check |
|---|---:|---|---:|---:|---:|---|
| DS | 150 | cam0 | 0.2533 | 0.2951 | 0.3889 | pass(axis) |
| DS | 150 | cam1 | 0.2388 | 0.2981 | 0.3820 | pass(axis) |
| KB/equidistant | 150 | cam0 | 0.2608 | 0.3124 | 0.4069 | pass(axis) |
| KB/equidistant | 150 | cam1 | 0.2506 | 0.3171 | 0.4042 | pass(axis) |
| Omni | 150 | cam0 | 0.2541 | 0.2918 | 0.3869 | pass(axis) |
| Omni | 150 | cam1 | 0.2470 | 0.3001 | 0.3887 | pass(axis) |
| DS | 180 | cam0 | 0.2650 | 0.3066 | 0.4053 | pass(axis) |
| DS | 180 | cam1 | 0.2623 | 0.3088 | 0.4052 | pass(axis) |
| DS | 90 | cam0 | 0.2378 | 0.2766 | 0.3648 | pass(axis) |
| DS | 90 | cam1 | 0.2299 | 0.2799 | 0.3622 | pass(axis) |

## Area-Weighted Ring Estimate

Ring values are estimated from cumulative FOV runs using FOV mask valid-pixel area as weights. This is useful for acceptance tracking; strict observation-level ring RMSE requires exporting per-corner residuals from Kalibr.

| Model | Ring | Camera | x std px | y std px | radial std px |
|---|---|---|---:|---:|---:|
| DS | 90-150 | cam0 | 0.2635 | 0.3073 | 0.4049 |
| DS | 150-180 | cam0 | 0.3108 | 0.3521 | 0.4696 |
| DS | 90-150 | cam1 | 0.2448 | 0.3101 | 0.3951 |
| DS | 150-180 | cam1 | 0.3461 | 0.3514 | 0.4933 |

## Notes

- `x std px` and `y std px` are parsed from Kalibr `reprojection error ... +- [x, y]`.
- `radial std px = sqrt(x_std^2 + y_std^2)` and is reported for visibility, while current gates are tracked on per-axis pixel std unless otherwise specified.
- DS is the primary model for acceptance; KB/equidistant is kept for downstream compatibility checks.
