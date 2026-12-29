#!/usr/bin/env bash
# Start the bridge (no-op if it is already running), then OBS on the NVIDIA GPU.
systemctl --user start zmk-bridge.service

__NV_PRIME_RENDER_OFFLOAD=1 __GLX_VENDOR_LIBRARY_NAME=nvidia obs "$@"
