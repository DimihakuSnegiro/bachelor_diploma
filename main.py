"""Совместимая точка запуска приложения из корня проекта."""

import sys
from pathlib import Path


SRC_DIR = Path(__file__).resolve().parent / "src"
sys.path.insert(0, str(SRC_DIR))

from gui.app import run_app


if __name__ == "__main__":
    raise SystemExit(run_app())
