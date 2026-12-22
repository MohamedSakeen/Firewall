"""CLI capture entrypoint delegating to the unified modular packet pipeline."""

import os
import sys
from pathlib import Path

BACKEND_DIR = str(Path(__file__).resolve().parent)
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)
os.chdir(BACKEND_DIR)

from engine.pipeline.sniffer_runner import run_capture_loop  # noqa: E402


if __name__ == "__main__":
    run_capture_loop()
