# Data Collection

## Camera-Only Calibration

Use single-frame static capture. Before capture:

- Switch cameras to manual exposure and manual gain.
- Use uniform lighting.
- Keep AprilGrid corners clear and sharp.
- Avoid motion blur, partial tags at mask boundaries, and strong reflections.

Recommended distances:

| Distance band | Range |
|---|---:|
| near | 0.5-0.8 m |
| middle | 1.0-1.5 m |
| far | 2.0-3.0 m |

If AprilTags remain stable and large enough, 3-4 m can be used. If tags become
too small, do not use farther poses.

## Pose Coverage

Assume the AprilGrid is roughly vertical. Capture from near to far, with
different board positions and tilts covering center, mid-field, and edge FOV.

Minimum counts:

| Calibration target | Minimum useful groups |
|---|---:|
| single-camera intrinsics | 30-60 images per camera |
| front stereo `c2 + c3` | 40 shared groups |
| adjacent pair extrinsics | 20-40 shared groups per pair |

## Current One-Bag Capture Plan

The current four-camera bag can be split into:

1. `c2 + c3` front stereo images.
2. `c1` single-camera intrinsic images.
3. `c1 + c2` shared images.
4. `c4` single-camera intrinsic images.
5. `c3 + c4` shared images.

For `c1 + c2` and `c3 + c4`, use the largest practical FOV mask for calibration
because the same board may appear near FOV90 in one camera and near FOV150 in
the other.

## Camera + IMU Calibration

Use continuous capture with four cameras + IMU. The front stereo pair must see
the target throughout enough of the sequence. Excite all six degrees of freedom:

- Up/down movement repeated about 3 times.
- Left/right movement repeated about 3 times.
- Near/far movement repeated about 3 times.
- Roll, pitch, and yaw rotations.

Move fast enough to excite the IMU, but keep AprilGrid detection usable.
