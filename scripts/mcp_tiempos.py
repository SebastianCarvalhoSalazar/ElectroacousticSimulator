"""Tiempos del MCP frente al servicio directo y a la línea base (criterio A8 de docs/mcp/plan.md).

Uso: python scripts/mcp_tiempos.py [salida.json]

Para cada herramienta: el mismo cálculo llamando a los servicios directamente (``servicio_s``) y con
``tools/call`` por un cliente MCP en memoria (``mcp_s``). Mediana de ``REPS`` repeticiones de pared con las cachés del
servidor vacías antes de cada una, para que las dos rutas hagan el mismo trabajo. Sobrecoste = mcp − servicio;
criterio: ≤ 10 % del servicio + 50 ms. La trayectoria se mide una vez como trabajo (iniciar + consultar cada 0,2 s).
"""

from __future__ import annotations

import asyncio
import json
import statistics
import sys
import time
import warnings
from pathlib import Path

import numpy as np

from acoustic_beamforming.fir import FIRSpec
from acoustic_beamforming.matrix import Matriz, escalar, medir, trayectoria
from acoustic_beamforming.steering import direction
from electroacoustic_simulator import array, loudspeaker, presets
from electroacoustic_simulator.mcp_server import build_server
from electroacoustic_simulator.mcp_server import herramientas as h

ES_ROOT = Path(__file__).resolve().parents[1]
REPS = 3


def _limpiar() -> None:
    h._banco.cache_clear()
    h._matriz.cache_clear()


def _med(fn) -> float:
    ts = []
    for _ in range(REPS):
        _limpiar()
        t0 = time.perf_counter()
        fn()
        ts.append(time.perf_counter() - t0)
    return statistics.median(ts)


def servicios() -> dict:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        sp = presets.pc68()
    centros = np.array([f for f in h.TERCIOS_HZ if 10 <= f <= 20000], float)
    f = np.unique(np.concatenate([loudspeaker.log_frequencies(10, 20000), centros]))
    box = loudspeaker.BoxSpec(0.089, 0.089, 0.1)
    cfg, base = h._cfg_matriz()
    spec = FIRSpec()
    grid = array.fir_grid(spec, array.fir_fft_size(spec.fs, spec.taps))

    def matriz():
        mz = Matriz({**cfg, "f_Hz": 1000.0}, base)
        u0 = direction(40.0, 0.0)
        q, _ = escalar(mz, u0, mz.design(u0)[0], 1.0)
        medir(mz, u0, q, 2e-3)

    def bank():
        return array.make_bank(sp, 0.306, 16, 120)

    return {
        "eas_simular_altavoz": lambda: loudspeaker.simulate(sp, f),
        "eas_simular_altavoz+caja": lambda: loudspeaker.simulate(sp, f, box=box),
        "eas_generar_banco": lambda: bank().gain_statistics(),
        "eas_disenar_arreglo": lambda: array.design(bank(), array.ArraySpec(), 1.0, "robust", n_estimation=40),
        "eas_disenar_fir": lambda: array.fir(array.make_bank(sp, 0.306, 16, 120, f=grid), array.ArraySpec(), spec, 1.0,
                                             "robust", 40, xmax_m=sp.xmax_m, enforce_limits=True, check_bank=bank()),
        "eas_disenar_matriz": matriz,
    }


LLAMADAS = {
    "eas_simular_altavoz": ("eas_simular_altavoz", {}),
    "eas_simular_altavoz+caja": ("eas_simular_altavoz", {"caja": {"profundidad_mm": 100}}),
    "eas_generar_banco": ("eas_generar_banco", {}),
    "eas_disenar_arreglo": ("eas_disenar_arreglo", {}),
    "eas_disenar_fir": ("eas_disenar_fir", {}),
    "eas_disenar_matriz": ("eas_disenar_matriz", {}),
}


async def _mcp(srv) -> tuple[dict, dict]:
    import mcp

    out, traj = {}, {}
    async with mcp.Client(srv) as c:
        for k, (n, a) in LLAMADAS.items():
            ts = []
            for _ in range(REPS):
                _limpiar()
                t0 = time.perf_counter()
                r = await c.call_tool(n, a)
                ts.append(time.perf_counter() - t0)
                assert not r.is_error, r.content[0].text
            out[k] = statistics.median(ts)
        _limpiar()
        t0 = time.perf_counter()
        s = (await c.call_tool("eas_iniciar_trayectoria", {})).structured_content
        traj["iniciar_s"] = time.perf_counter() - t0
        while True:
            r = (await c.call_tool("eas_consultar_trabajo", {"id_trabajo": s["id_trabajo"]})).structured_content
            if r["estado"] != "en_curso":
                break
            await asyncio.sleep(0.2)
        traj["total_s"] = time.perf_counter() - t0
        traj["estado"] = r["estado"]
    return out, traj


def main() -> None:
    dest = Path(sys.argv[1]) if len(sys.argv) > 1 else ES_ROOT / "docs" / "mcp" / "tiempos.json"
    srv = build_server()
    serv = {k: _med(fn) for k, fn in servicios().items()}
    mcp_t, traj = asyncio.run(_mcp(srv))
    cfg, base = h._cfg_matriz()
    t0 = time.perf_counter()
    trayectoria({**cfg, "f_Hz": 1000.0}, base)
    traj["servicio_s"] = time.perf_counter() - t0
    filas = {}
    for k in LLAMADAS:
        sobre = mcp_t[k] - serv[k]
        filas[k] = {"servicio_s": serv[k], "mcp_s": mcp_t[k], "sobrecoste_s": sobre,
                    "limite_s": 0.10 * serv[k] + 0.050, "cumple": bool(sobre <= 0.10 * serv[k] + 0.050)}
    sobre = traj["total_s"] - traj["servicio_s"]
    traj.update({"sobrecoste_s": sobre, "limite_s": 0.10 * traj["servicio_s"] + 0.050,
                 "cumple": bool(sobre <= 0.10 * traj["servicio_s"] + 0.050),
                 "nota": "el total incluye la espera de sondeo (consulta cada 0,2 s)"})
    base_json = json.loads((ES_ROOT / "docs" / "mcp" / "linea_base.json").read_text(encoding="utf-8"))
    res = {"fecha": time.strftime("%Y-%m-%d"), "repeticiones": REPS, "herramientas": filas, "trayectoria": traj,
           "linea_base_s": base_json["tiempos"],
           "criterio": "sobrecoste del MCP ≤ 10 % del servicio + 50 ms (A8)"}
    dest.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for k, v in filas.items():
        print(f"{k:28s} servicio {v['servicio_s']:7.3f} s  mcp {v['mcp_s']:7.3f} s  sobrecoste {v['sobrecoste_s']:+.3f} s"
              f"  {'cumple' if v['cumple'] else 'NO CUMPLE'}", file=sys.stderr)
    print(f"{'trayectoria (trabajo)':28s} servicio {traj['servicio_s']:7.3f} s  mcp {traj['total_s']:7.3f} s  "
          f"sobrecoste {sobre:+.3f} s  {'cumple' if traj['cumple'] else 'NO CUMPLE'}", file=sys.stderr)


if __name__ == "__main__":
    main()
