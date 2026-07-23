# Dataset Index

Large ROS bags are not stored in this repository. Keep datasets in WSL and
record their paths and hashes here.

## 20260721 Data

| Purpose | Path |
|---|---|
| camera-only four-fisheye calibration | `/home/grace/UMIdata_20260721/calibration_single_20260721_202054/bags/calibration_single_20260721_202054.bag` |
| camera + IMU calibration | `/home/grace/UMIdata_20260721/cam_imu_20260721_205059/bags/cam_imu_20260721_205059.bag` |
| room-scene validation | `/home/grace/UMIdata_20260721/cam_imu_20260721_205401/bags/cam_imu_20260721_205401.bag` |
| occlusion/aperture masks | `/home/grace/umi_masks/calibration_single_20260721_162033/generated_masks/masks` |
| FOV-zone masks | `/home/grace/umi_masks/calibration_single_20260721_162033/generated_masks/fov_zone_masks` |

## Bag Facts

Camera-only bag:

- Duration: about 1528 s.
- Messages: 948.
- Four compressed image topics, 237 frames each.

Camera+IMU bag:

- Duration: about 88 s.
- Camera messages: about 2664 per front topic.
- IMU messages: 17653.
