# Calibration Project Layout

`calibration/` is the offline processing side of the UMI calibration workflow.
It assumes data has already been collected by `device/umitools` and copied to
WSL Ubuntu 22.04 or a native Ubuntu 22.04 machine.

## Directory Map

```text
calibration/
  README.md
  configs/
    aprilgrid_6x6.yaml
    imu_allan_input.yaml
    topics.yaml
    calibration_policy.yaml
  docker/
    README.md
    export_kalibr_image.sh
    import_kalibr_image.sh
  scripts/
    generate_fisheye_masks.py
    generate_fov_zone_masks.py
    prepare_camera_bags.py
    prepare_front_stereo_imu_bag.py
    check_four_camera_timing.py
    check_pair_timing.py
    check_kalibr_env.py
    setup_ubuntu22.sh
    filter_fov_boundary_frames.py
    filter_fov_by_kalibr_detection.py
    find_kalibr_commands.sh
    report_fov_rmse.py
    run_front_stereo_pipeline.sh
    run_front_stereo_calib.sh
    run_rear_pairs_calib.sh
    run_front_stereo_imu_calib.sh
    run_in_kalibr_docker.sh
    summarize_kalibr_results.py
  docs/
    method.md
    data_collection.md
    calibration_steps.md
    result_acceptance.md
    concepts.md
    feishu_doc_revision.md
    runtime_validation_20260723.md
  datasets/
    README.md
  results/
    README.md
```

## Configs

- `aprilgrid_6x6.yaml`: Kalibr AprilGrid target. Current target is 6 x 6,
  `tagSize = 0.088 m`, `tagSpacing = 0.300`.
- `imu_allan_input.yaml`: BMI270 IMU noise parameters used by Kalibr.
- `topics.yaml`: Mapping between physical IDs `c1-c4`, engineering names, and
  ROS topics.
- `calibration_policy.yaml`: Current dataset paths, FOV gates, capture policy,
  and model policy.

## Docker

- `docker/README.md`: Host dependencies, Kalibr image assumptions, and
  environment verification steps for Ubuntu 22.04 / WSL.
- `docker/export_kalibr_image.sh`, `docker/import_kalibr_image.sh`: Save and
  load the validated Kalibr Docker image for another machine.

## Scripts

- `generate_fisheye_masks.py`: Create occlusion/aperture masks from white-wall
  or mask-source camera data.
- `generate_fov_zone_masks.py`: Create 90/150/180 deg FOV-zone masks from the
  aperture masks.
- `prepare_camera_bags.py`: Decode synchronized four-camera compressed images,
  apply masks, and export Kalibr-ready mono8 pair bags.
- `prepare_front_stereo_imu_bag.py`: Create a front-stereo + IMU bag for
  Kalibr camera-IMU calibration.
- `check_four_camera_timing.py`, `check_pair_timing.py`: Inspect timestamp
  alignment before calibration.
- `check_kalibr_env.py`: Verify Kalibr command and Python module availability.
- `setup_ubuntu22.sh`: Check host-side Ubuntu/WSL dependencies and optionally
  install common packages with `INSTALL_SYSTEM=1`.
- `filter_fov_boundary_frames.py`, `filter_fov_by_kalibr_detection.py`: Remove
  frames where target detection is poor or clipped by FOV boundaries.
- `find_kalibr_commands.sh`: Locate Kalibr executables and setup files inside a
  container or ROS environment.
- `report_fov_rmse.py`: Generate cumulative FOV and area-weighted ring RMSE
  reports from Kalibr result text files.
- `run_front_stereo_pipeline.sh`: One-command front-stereo preprocessing,
  Kalibr model/FOV runs, and RMSE report generation.
- `run_front_stereo_calib.sh`: Run FOV90/FOV150/FOV180 front-stereo model
  comparisons.
- `run_rear_pairs_calib.sh`: Run `c1+c2` and `c3+c4` adjacent-pair calibration.
- `run_front_stereo_imu_calib.sh`: Run Kalibr camera-IMU calibration using the
  accepted front-stereo camchain.
- `run_in_kalibr_docker.sh`: Run any command through the Kalibr ROS Noetic
  Docker image with `/home/grace` and the repository mounted.
- `summarize_kalibr_results.py`: Produce a compact Markdown summary from Kalibr
  YAML and result text files.

## Docs

- `method.md`: Calibration method, model policy, and IMU alignment policy.
- `data_collection.md`: Capture requirements and pose coverage.
- `calibration_steps.md`: End-to-end command sequence.
- `result_acceptance.md`: Required outputs and pass/fail gates.
- `concepts.md`: Short glossary.
- `feishu_doc_revision.md`: Clean draft for updating the Feishu document.
- `runtime_validation_20260723.md`: Actual WSL/Docker validation notes from
  running the current scripts on the 20260721 datasets.

## Dataset And Result Policy

Large bags, processed image folders, PDFs, and Kalibr intermediate outputs
should stay outside Git. Keep paths, hashes, and summaries in `datasets/` and
`results/`.
