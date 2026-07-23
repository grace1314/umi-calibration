# Results

Kalibr outputs are not committed by default because reports and intermediate
bags can be large. For each accepted run, keep a small Markdown summary and
record the external result path.

Recommended summary fields:

- Date and dataset path.
- Command and model.
- FOV mask policy.
- Per-camera reprojection error.
- FOV-zone RMSE.
- Baseline or adjacent-pair transform.
- `T_cam_imu` and `timeshift_cam_imu` for IMU runs.
- Pass/fail decision against `docs/result_acceptance.md`.
