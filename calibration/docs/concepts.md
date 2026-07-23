# Concepts

- Intrinsics: camera projection parameters, including focal lengths, principal
  point, and model-specific fisheye parameters.
- Extrinsics: rigid transform between coordinate frames.
- DS: Double Sphere model, useful for wide-FOV fisheye cameras.
- KB / Equidistant: Kannala-Brandt-like fisheye model commonly needed by VIO
  systems.
- Omni + Radtan: omnidirectional projection with radial-tangential distortion.
- AprilGrid: AprilTag-based calibration target used by Kalibr.
- Reprojection error: pixel distance between observed and projected target
  corners.
- `T_cn_cnm1`: Kalibr transform from the previous camera frame to the current
  camera frame in a camera chain.
- `T_cam_imu`: transform from IMU frame to camera frame in Kalibr output.
- `timeshift_cam_imu`: Kalibr camera-to-IMU time offset. Interpret together
  with camera exposure timing and timestamp convention.
