# Calibration Artifacts

Files committed in this directory are tracked with Git LFS. The largest
camera+IMU bag and Kalibr Docker image tarball may be published separately as
release assets if Git LFS upload is unavailable or too slow.

## Repository Contents

```text
artifacts/
  datasets/
    calibration_single_20260721_202054.bag
  masks/
    umi_masks_20260721_162033_generated_masks.tar.gz
  SHA256SUMS.txt
```

## Separate Large Assets

```text
artifacts/datasets/cam_imu_20260721_205059.bag
artifacts/docker/kalibr_filtered_umi.tar.gz
```

These files are kept in the same local paths when available. If they are
downloaded from a release page or shared storage, place them back at the paths
above before running camera+IMU validation or importing the prebuilt Kalibr
image.

## Usage

Install Git LFS before cloning or pulling:

```bash
git lfs install
git clone https://github.com/grace1314/umi-calibration.git
cd umi-calibration
git lfs pull
```

Verify files:

```bash
sha256sum --ignore-missing -c artifacts/SHA256SUMS.txt
```

Load the Kalibr Docker image:

```bash
bash calibration/docker/import_kalibr_image.sh artifacts/docker/kalibr_filtered_umi.tar.gz
export UMI_KALIBR_IMAGE=kalibr:filtered-umi
```

If the Docker tarball is not present, build or pull a Kalibr image and set
`UMI_KALIBR_IMAGE` to that image tag.

Unpack masks:

```bash
mkdir -p /home/grace/umi_masks/calibration_single_20260721_162033
tar -C /home/grace/umi_masks/calibration_single_20260721_162033 \
  -xzf artifacts/masks/umi_masks_20260721_162033_generated_masks.tar.gz
```

Run the front-stereo pipeline from the downloaded artifacts:

```bash
UMI_KALIBR_IMAGE=kalibr:filtered-umi \
UMI_CAMERA_ONLY_BAG=$(pwd)/artifacts/datasets/calibration_single_20260721_202054.bag \
UMI_MASK_ROOT=/home/grace/umi_masks/calibration_single_20260721_162033/generated_masks/masks \
UMI_FOV_MASK_ROOT=/home/grace/umi_masks/calibration_single_20260721_162033/generated_masks/fov_zone_masks \
UMI_RUN_ROOT=/home/grace/umi-calibration-runs/front_stereo_test \
  bash calibration/scripts/run_front_stereo_pipeline.sh
```

The camera+IMU bag is used for later camera-IMU calibration validation.
