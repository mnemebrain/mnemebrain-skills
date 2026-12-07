"""EXPERIMENTAL, disposable Pilot 0 tooling. Nothing here is promoted to production."""

import os

# Force CPU before anything imports torch: on the owner's machine the NVIDIA
# driver/library mismatch crashes torch on the GPU.
os.environ.setdefault("CUDA_VISIBLE_DEVICES", "")
