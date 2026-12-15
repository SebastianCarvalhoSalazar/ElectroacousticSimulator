"""Línea base del MCP: versiones, cifras de referencia publicadas y tiempos de los servicios.

Uso: python scripts/mcp_linea_base.py [salida.json] [--sin-trayectoria]

Las cifras se leen de los JSON publicados en AcousticSourceModeling (ASM) y AcousticBeamforming (ABF); no se
recalculan. Los tiempos son de pared (``time.perf_counter``), mediana de ``REPS`` repeticiones salvo la
trayectoria completa (una sola). La matriz se importa de la librería si existe (``acoustic_beamforming.matrix``) y,
si no, del script del experimento, para poder medir antes y después de la Fase 1 con el mismo código.
"""

from __future__ import annotations

import importlib.util
import json
import os
import platform
import subprocess
import sys
import time
import warnings
from pathlib import Path

import numpy as np

import acoustic_beamforming
import acoustic_source_modeling
from acoustic_source_modeling.data.loaders import REPO_ROOT as ASM_ROOT

ES_ROOT = Path(__file__).resolve().parents[1]
ABF_ROOT = Path(acoustic_beamforming.__file__).resolve().parents[2]
REPS = 3
SEED_PUBLICADA = 2026 + 306  # semilla de los bancos publicados con σ_Bl = 30,6 %


def _git(root: Path) -> str:
    r = subprocess.run(["git", "-C", str(root), "rev-parse", "--short", "HEAD"], capture_output=True, text=True)
    return r.stdout.strip() or "desconocido"


def _version(mod: str) -> str | None:
    try:
        from importlib.metadata import version

        return version(mod)
    except Exception:
        return None


def _matriz_module():
    try:
        from acoustic_beamforming import matrix

        return matrix, "acoustic_beamforming.matrix"
    except ImportError:
        spec = importlib.util.spec_from_file_location("matriz_direccion", ABF_ROOT / "experiments" / "matriz_direccion.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod, "experiments/matriz_direccion.py"


def _t(fn, reps=REPS):
    ts, out = [], None
    for _ in range(reps):
        t0 = time.perf_counter()
        out = fn()
        ts.append(time.perf_counter() - t0)
    return float(np.median(ts)), out


def referencias() -> dict:
    caja = json.loads((ASM_ROOT / "docs" / "resultados" / "caja_cerrada.json").read_text(encoding="utf-8"))
    diseno = json.loads((ABF_ROOT / "results" / "diseno_pc68" / "diseno.json").read_text(encoding="utf-8"))
    fir = json.loads((ABF_ROOT / "results" / "fir_pc68" / "fir.json").read_text(encoding="utf-8"))
    mz = json.loads((ABF_ROOT / "results" / "matriz_8x8" / "resumen.json").read_text(encoding="utf-8"))
    cap = json.loads((ABF_ROOT / "results" / "matriz_capitulos" / "resumen.json").read_text(encoding="utf-8"))
    rob = cap["casos"]["robusto_1000"]
    return {
        "caja_cerrada_89mm_forro": {f"{u['profundidad_m']:g}": {c: u[c] for c in ("fc_hz", "qtc", "rizado_db",
                                                                                  "volumen_aire_l")}
                                    for u in caja["unidad"] if u["lado_m"] == 0.089 and u["forro"]
                                    and u["profundidad_m"] in (0.05, 0.10, 0.20)},
        "diseno_pc68_AC_p50_dB": {f"{p['f_Hz']:g}": p["actual"]["AC_dB"]["p50"] for p in diseno["performance"]},
        "fir_pc68": {"check_summary": fir["check_summary"], "max_input_pa": fir["max_input"]["pa"],
                     "eq_low_hz": fir["eq"]["low_hz"]},
        "matriz_8x8": {k: mz[k] for k in ("n_instantes", "contraste_p50_dB", "contraste_p5_min_dB", "dif_deg",
                                         "banco_sha256")},
        "matriz_capitulos_robusto_1000": {"contraste_dB": rob["contraste_dB"], "excursion_p95_mm": rob["excursion_p95_mm"],
                                          "xmax_mm": rob["xmax_mm"], "pico": rob["pico"]},
        "matriz_capitulos_rejilla": cap["casos"]["rejilla"],
    }


def tiempos(trayectoria: bool) -> dict:
    from acoustic_beamforming.fir import FIRSpec

    from electroacoustic_simulator import array, loudspeaker as ls, presets

    warnings.simplefilter("ignore")
    t: dict[str, float] = {}
    t["preset_pc68_s"], sp = _t(presets.pc68, 1)
    f = ls.log_frequencies()
    t["altavoz_400f_s"], _ = _t(lambda: ls.simulate(sp, f))
    if ls.HAS_ENCLOSURE:
        t["altavoz_caja_400f_s"], _ = _t(lambda: ls.simulate(sp, f, box=ls.BoxSpec(0.089, 0.089, 0.10)))
    t["banco_16x120_tercios_s"], bank = _t(lambda: array.make_bank(sp, 0.306, 16, 120, seed=SEED_PUBLICADA))
    t["diseno_robusto_16_s"], _ = _t(lambda: array.design(bank, array.ArraySpec(), 1.0, "robust"))
    spec = FIRSpec()
    grid = array.fir_grid(spec, array.fir_fft_size(spec.fs, spec.taps))
    t["banco_16x120_rejilla_fir_s"], gb = _t(lambda: array.make_bank(sp, 0.306, 16, 120, seed=SEED_PUBLICADA, f=grid), 1)
    t["fir_robusto_16_xmax_s"], _ = _t(lambda: array.fir(gb, array.ArraySpec(), spec, 1.0, "robust", 40,
                                                        xmax_m=sp.xmax_m, enforce_limits=True, check_bank=bank), 1)
    mod, origen = _matriz_module()
    cfg_path = ABF_ROOT / "examples" / "matriz_8x8.json"
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    t["matriz_carga_s"], mz = _t(lambda: mod.Matriz(cfg, cfg_path.parent), 1)
    from acoustic_beamforming.steering import direction

    u0 = direction(40.0, 0.0)

    def una():
        q, Hb = mz.design(u0)
        return mz.evaluate(u0, q, Hb)

    t["matriz_una_direccion_s"], _ = _t(una)
    if trayectoria:
        t["matriz_trayectoria_1080_s"], _ = _t(lambda: mod.run(cfg_path, None), 1)
    t["_matriz_origen"] = origen
    return t


def main(argv: list[str]) -> dict:
    args = [a for a in argv if not a.startswith("--")]
    out = Path(args[0]) if args else ES_ROOT / "docs" / "mcp" / "linea_base.json"
    try:
        import mcp

        mcp_v = getattr(mcp, "__version__", None) or _version("mcp")
    except ImportError:
        mcp_v = None
    res = {
        "fecha": time.strftime("%Y-%m-%d"),
        "entorno": {"python": platform.python_version(), "sistema": platform.platform(), "cpus": os.cpu_count(),
                    "numpy": np.__version__, "scipy": _version("scipy"), "mcp": mcp_v,
                    "streamlit": _version("streamlit"), "plotly": _version("plotly")},
        "commits": {"ASM": _git(ASM_ROOT), "ABF": _git(ABF_ROOT), "ES": _git(ES_ROOT)},
        "paquetes": {"acoustic_source_modeling": _version("acoustic-source-modeling"),
                     "acoustic_beamforming": _version("acoustic-beamforming"),
                     "electroacoustic_simulator": _version("electroacoustic-simulator")},
        "referencias_publicadas": referencias(),
        "tiempos": tiempos("--sin-trayectoria" not in argv),
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return res


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1:])["tiempos"], indent=2), file=sys.stderr)
