#!/usr/bin/env python3
"""Preserve or restore the factory SC233HGS AE route for true automatic mode."""

import os
import shutil
from pathlib import Path


IQ_PATH = Path("/opt/ros/noetic/share/seeker_cam_bridge/launch/sc233hgs_default_default.json")
BACKUP_PATH = IQ_PATH.with_suffix(IQ_PATH.suffix + ".umitools-original")
def main():
    if not IQ_PATH.exists():
        raise SystemExit(f"IQ file not found: {IQ_PATH}")
    if not BACKUP_PATH.exists():
        shutil.copy2(IQ_PATH, BACKUP_PATH)
        print("Saved factory AE route; no IQ changes were made")
        return

    temporary = IQ_PATH.with_suffix(IQ_PATH.suffix + ".tmp")
    shutil.copy2(BACKUP_PATH, temporary)
    os.replace(temporary, IQ_PATH)
    print("Restored factory AE route for automatic exposure mode")


if __name__ == "__main__":
    main()
