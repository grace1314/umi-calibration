# Calibration Steps

## 1. Check Input Bags

Kalibr/ROS commands should run inside the ROS Noetic Kalibr environment. On the
current WSL host, use:

```bash
cd /home/grace/umi-calibration-work
bash calibration/scripts/run_in_kalibr_docker.sh <command>
```

For example:

```bash
bash calibration/scripts/run_in_kalibr_docker.sh rosbag info /home/grace/UMIdata_20260721/calibration_single_20260721_202054/bags/calibration_single_20260721_202054.bag
```

```bash
rosbag info /home/grace/UMIdata_20260721/calibration_single_20260721_202054/bags/calibration_single_20260721_202054.bag
rosbag info /home/grace/UMIdata_20260721/cam_imu_20260721_205059/bags/cam_imu_20260721_205059.bag
```

Expected current data:

- Camera-only bag: 237 synchronized four-camera groups.
- Camera+IMU bag: about 88 s, four cameras around 30 Hz, IMU around 200 Hz.

## 2. Generate Masks

Occlusion/aperture masks:

```bash
python3 calibration/scripts/generate_fisheye_masks.py \
  --bag /path/to/white_wall_or_mask_source.bag \
  --out /home/grace/umi_masks/calibration_single_20260721_162033/generated_masks
```

FOV-zone masks:

```bash
python3 calibration/scripts/generate_fov_zone_masks.py \
  --generated-mask-root /home/grace/umi_masks/calibration_single_20260721_162033/generated_masks
```

Mask convention: `255 = valid`, `0 = invalid`.

## 3. Prepare Camera-Only Bags

```bash
python3 calibration/scripts/prepare_camera_bags.py \
  --input-bag /home/grace/UMIdata_20260721/calibration_single_20260721_202054/bags/calibration_single_20260721_202054.bag \
  --mask-root /home/grace/umi_masks/calibration_single_20260721_162033/generated_masks/masks \
  --fov-mask-root /home/grace/umi_masks/calibration_single_20260721_162033/generated_masks/fov_zone_masks \
  --output-root /home/grace/UMIdata_20260721/calibration_single_20260721_202054/processed \
  --mask-kind aperture
```

This exports:

- `front_left_right_aperture.bag`
- `rear_left_to_left_aperture.bag`
- `rear_right_to_right_aperture.bag`
- `front_left_right_fov90.bag`
- `front_left_right_fov150.bag`
- `front_left_right_fov180.bag`

## 4. Calibrate Front Stereo

```bash
bash calibration/scripts/run_front_stereo_calib.sh
```

Current known good front-stereo result:

- Primary: FOV150 DS.
- Baseline: about 96.74 mm.
- FOV90 / FOV150 / FOV180 results satisfy the planned RMSE gates.

## 5. Calibrate Rear Attachments

```bash
bash calibration/scripts/run_rear_pairs_calib.sh
```

The rear pair workflow estimates:

- `c1 -> c2` using `bleft + left`.
- `c4 -> c3` using `bright + right`.

After this step, combine the pairwise transforms into one four-camera rig tree.

## 6. Prepare Front Stereo + IMU Bag

```bash
python3 calibration/scripts/prepare_front_stereo_imu_bag.py \
  --input-bag /home/grace/UMIdata_20260721/cam_imu_20260721_205059/bags/cam_imu_20260721_205059.bag \
  --fov-mask-root /home/grace/umi_masks/calibration_single_20260721_162033/generated_masks/fov_zone_masks \
  --fov 150 \
  --output-bag /home/grace/UMIdata_20260721/cam_imu_20260721_205059/processed_fov_only/front_left_right_imu_fov150.bag \
  --image-output-root /home/grace/UMIdata_20260721/cam_imu_20260721_205059/processed_fov_only/images
```

## 7. Calibrate Front Stereo + IMU

```bash
bash calibration/scripts/run_front_stereo_imu_calib.sh
```

Current known good result:

- `c2`/left time shift: about `-10.97 ms`.
- `c3`/right time shift: about `-10.97 ms`.
- Front stereo baseline remains about `96.74 mm`.

## 8. Summarize Results

```bash
python3 calibration/scripts/summarize_kalibr_results.py \
  --result-root /home/grace/UMIdata_20260721/calibration_single_20260721_202054/kalibr_front
```
