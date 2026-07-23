# Calibration Method

## Problem Definition

Estimate:

- Intrinsics for `c1`, `c2`, `c3`, `c4`.
- Extrinsics between adjacent cameras.
- Front stereo + IMU spatial extrinsics.
- Camera-to-IMU time shift.

The rig is treated as rigid. The front pair `c2 + c3` is calibrated first and
used as the stable reference because it has the strongest shared FOV.

## Camera Model Policy

Use Kalibr's DS model as the primary validation model for the fisheye optics.
Run KB/equidistant and Omni as comparison models for the front stereo pair.

Recommended model order:

1. `ds-none`: primary model for native validation.
2. `pinhole-equi`: downstream-compatible candidate for KB-like consumers.
3. `omni-radtan`: comparison candidate for wide-FOV stability checks.

Do not select a model only by global average reprojection error. Also check
per-camera residuals, FOV-zone residuals, physical baseline plausibility, and
downstream compatibility.

## FOV-Zone Evaluation

Use masks for 90, 150, and 180 deg zones. Since the 150 deg mask contains the
90 deg region, and 180 deg contains 150 deg, compare the cumulative errors and
optionally compute ring-band errors by subtracting inner-zone observations from
outer-zone observations.

Primary acceptance:

- 90 deg: RMSE < 0.3 px.
- 150 deg: RMSE < 0.5 px.
- 180 deg: RMSE < 0.8 px.

## IMU Alignment

Use the already calibrated front stereo camchain as input to
`kalibr_calibrate_imu_camera`. The four cameras are assumed to be synchronized
and globally exposed. The camera-IMU time shift should be interpreted against
exposure timing: the IMU should align close to the middle of the camera exposure
window, plus small transport and timestamping offsets.

Compare `c2` and `c3` time shifts. Consistent shifts indicate front stereo
synchronization is stable.
