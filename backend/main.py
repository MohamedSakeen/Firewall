"""CLI capture entrypoint delegating to the unified modular packet pipeline."""

import logging
import os
import sys
from pathlib import Path

BACKEND_DIR = str(Path(__file__).resolve().parent)
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)
os.chdir(BACKEND_DIR)

from engine.pipeline.sniffer_runner import run_capture_loop  # noqa: E402


def _configure_console_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%H:%M:%S",
        stream=sys.stdout,
    )


if __name__ == "__main__":
    _configure_console_logging()
    logging.getLogger("main").info("Starting ValaiAran packet capture pipeline")
    try:
        run_capture_loop()
    except KeyboardInterrupt:
        logging.getLogger("main").info("ValaiAran capture stopped")
