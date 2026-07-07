# UMI Calibration Module

## Overview
This module is part of the UMI (Unmanned Mobile Interface) device development project.
It supports two calibration backends — **kalibr** and **basalt** — selectable depending on the use case.

| Backend | Source | Best for |
|---------|--------|----------|
| **kalibr** | [ethz-asl/kalibr](https://github.com/ethz-asl/kalibr) | Camera intrinsics, camera-IMU extrinsics (ROS-based) |
| **basalt** | [VladyslavUsenko/basalt](https://github.com/VladyslavUsenko/basalt) | Visual-inertial calibration, faster optimization |

## Structure
```
umi-calibration/
├── backends/
│   ├── kalibr/     # submodule — ethz-asl/kalibr
│   └── basalt/     # submodule — VladyslavUsenko/basalt
├── src/            # UMI calibration source code
├── include/        # Header files
├── config/         # Configuration files
├── docs/           # Documentation
└── build/          # Build artifacts
```

## Getting Started

Clone with submodules:
```bash
git clone --recurse-submodules https://github.com/R-Daneel-Lab/umi-calibration.git
```

Or if already cloned:
```bash
git submodule update --init --recursive
```

## Installation

### Requirements
- C++17 or later
- Python 3.8+
- ROS (Robot Operating System)
- CMake 3.10+

### Build
```bash
mkdir -p build
cd build
cmake ..
make
```

## Development
[Add development guidelines here]

## License
[Add license information]
