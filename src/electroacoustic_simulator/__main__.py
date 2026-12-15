"""Arranca el visualizador: ``electroacoustic-sim`` o ``python -m electroacoustic_simulator``.

Necesita el extra ``[app]`` (Streamlit y Plotly): ``python -m pip install -e ".[app]"``.
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

APP = Path(__file__).resolve().parent / "app" / "Inicio.py"


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    missing = [m for m in ("streamlit", "plotly") if importlib.util.find_spec(m) is None]
    if missing:
        print(f"Falta {', '.join(missing)}: instala el visualizador con  python -m pip install -e \".[app]\"",
              file=sys.stderr)
        return 2
    return subprocess.call([sys.executable, "-m", "streamlit", "run", str(APP), *args])


if __name__ == "__main__":
    raise SystemExit(main())
