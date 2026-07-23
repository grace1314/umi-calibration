#!/usr/bin/env bash
set -euo pipefail

TAR="${1:?usage: $0 <kalibr-image.tar>}"
docker load -i "${TAR}"
echo "Loaded Docker image from ${TAR}"
