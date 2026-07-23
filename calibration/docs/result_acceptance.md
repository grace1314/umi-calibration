# Result Acceptance

## Required Outputs

Each calibration run should save:

- Input bag path.
- Target YAML.
- Camera/IMU topics.
- Camera model.
- Mask policy.
- Kalibr command.
- Kalibr camchain YAML.
- Kalibr result text.
- Kalibr report PDF.
- A short Markdown summary.

## Camera-Only Acceptance

Front stereo:

| FOV | RMSE gate |
|---|---:|
| 90 deg | < 0.3 px |
| 150 deg | < 0.5 px |
| 180 deg | < 0.8 px |

The repository report script tracks Kalibr's per-axis reprojection standard
deviation as the gate by default. It also reports `radial std px =
sqrt(x_std^2 + y_std^2)` for visibility.

For ring-band tracking, use:

```bash
python3 calibration/scripts/report_fov_rmse.py \
  --result-root <kalibr_front_result_root> \
  --fov-mask-root <fov_zone_masks> \
  --out <report.md>
```

The ring-band values are area-weighted estimates from cumulative FOV results.
Strict observation-level ring RMSE requires exporting or retaining per-corner
residuals from Kalibr.

Rear attachments:

- Report the effective masked FOV, because mechanical occlusion reduces usable
  rear-camera area.
- Check the transform against physical mounting geometry.
- Do not accept a result only because global reprojection error is low.

## Camera + IMU Acceptance

Check:

- Camera reprojection residuals.
- Gyroscope and accelerometer residuals.
- `T_cam_imu` physical plausibility.
- `timeshift_cam_imu` consistency between `c2` and `c3`.
- Whether the estimated time shift is plausible relative to camera exposure.

The current 20260721 FOV150 DS front stereo + IMU result completed successfully
with both front-camera time shifts around `-10.97 ms`.

## Downstream Export

Native validation should use DS. Export KB/Kannala-Brandt only after the DS
result is accepted, and re-check reprojection quality after conversion.
