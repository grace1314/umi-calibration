#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"
gcc -shared -fPIC -O2 -Wall -Wextra -o libumitools_exposure.so exposure_preload.c -ldl
