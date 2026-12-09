"""Arranca el visualizador: ``electroacoustic-sim`` o ``python -m electroacoustic_simulator``."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

APP = Path(__file__).resolve().parent / "app" / "Inicio.py"


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    return subprocess.call([sys.executable, "-m", "streamlit", "run", str(APP), *args])


if __name__ == "__main__":
    raise SystemExit(main())
