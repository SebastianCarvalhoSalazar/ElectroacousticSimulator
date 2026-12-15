"""Evaluación de un agente que usa el servidor MCP (criterio A9 de docs/mcp/plan.md).

Uso:
  python scripts/mcp_evaluacion.py referencias        # calcula las respuestas esperadas → docs/mcp/evaluacion/
  python scripts/mcp_evaluacion.py correr [--reservadas] [--paralelo N] [--solo E1,E2] [--repeticiones N]
                                     [--hilos-blas N]

Preguntas realistas de varios pasos con respuesta verificable (Anthropic, «Writing effective tools for agents»,
2025): 10 de evaluación y 3 reservadas, que no se usan para ajustar descripciones. Las respuestas esperadas se
calculan con las mismas funciones del servidor (la paridad con lo publicado la prueban tests/test_mcp.py); aquí se
evalúa si un agente sabe encadenar las herramientas. El agente es el CLI de Claude Code en modo no interactivo
(``claude -p``) con solo este servidor MCP y sin herramientas propias; cada pregunta pide terminar con una línea JSON
de claves fijas, que se califica con tolerancias fijadas aquí antes de correr. Se registran precisión, llamadas a
herramientas, llamadas con error, tokens y duración. No se registra el identificador del modelo.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata
import warnings
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ES_ROOT = Path(__file__).resolve().parents[1]
DIR = ES_ROOT / "docs" / "mcp" / "evaluacion"
SEMILLA_PUBLICADA = 2026 + 306

FIN = ("Al final, escribe una última línea que sea solo un objeto JSON con exactamente estas claves (números sin "
       "unidades, en las unidades indicadas): ")

# id, conjunto, pregunta, claves → tolerancia ("abs:x", "rel:x", "eq" o "txt" = contiene, sin acentos ni mayúsculas)
PREGUNTAS = [
    ("E1", "evaluacion",
     "Simula el Dayton PC68-4 en una caja cerrada trasera de 89 × 89 mm interiores, con forro, de 150 mm de "
     "profundidad. ¿Cuánto valen Q_TC y f_C? ¿Cuánto baja Q_TC frente a la misma caja con 100 mm de profundidad?",
     {"qtc": "rel:1e-3", "fc_hz": "rel:1e-3", "baja_qtc": "abs:2e-3"}),
    ("E2", "evaluacion",
     "En los resultados publicados de la caja cerrada (lado de 89 mm, con forro), ¿cuál es la menor profundidad "
     "publicada que da Q_TC ≤ 1 y cuánto vale ese Q_TC?",
     {"profundidad_m": "abs:1e-6", "qtc": "rel:1e-3"}),
    ("E3", "evaluacion",
     "Diseña el arreglo lineal robusto con los valores por defecto, pero con la semilla de los bancos publicados. "
     "¿En qué tercio de octava es mínimo el contraste mediano, cuánto vale, y la excursión p95 supera Xmax para "
     "1 Pa?",
     {"f_min_hz": "abs:0.01", "contraste_min_db": "abs:0.01", "supera_xmax": "eq"}),
    ("E4", "evaluacion",
     "Con el arreglo lineal robusto por defecto (semilla por defecto), compara el contraste mediano a 1 kHz con "
     "σ_Bl = 5 % y con σ_Bl = 30,6 %. ¿Cuántos dB se pierden con la dispersión mayor?",
     {"contraste_sigma5_db": "abs:0.01", "contraste_sigma30_6_db": "abs:0.01", "perdida_db": "abs:0.02"}),
    ("E5", "evaluacion",
     "Diseña los FIR robustos con los valores por defecto. ¿Cuál es la entrada máxima en dB SPL que mantiene la "
     "excursión p95 bajo Xmax y qué frecuencia la limita? Repite ecualizando desde 250 Hz: ¿cómo quedan?",
     {"db_spl_eq200": "abs:0.05", "f_limitante_eq200_hz": "abs:0.01", "db_spl_eq250": "abs:0.05",
      "f_limitante_eq250_hz": "abs:0.01"}),
    ("E6", "evaluacion",
     "Dirige la matriz 8 × 8 a φ = 30°, e = 20°. ¿Desde qué frecuencia aparecen lóbulos de rejilla para esa "
     "dirección? ¿Cuántos lóbulos visibles hay a 2500 Hz y a 3150 Hz, y en qué azimut está el más fuerte a 3150 Hz?",
     {"f_max_sin_rejilla_hz": "rel:1e-3", "n_lobulos_2500": "eq", "n_lobulos_3150": "eq",
      "phi_lobulo_mas_fuerte_3150_deg": "abs:0.1"}),
    ("E7", "evaluacion",
     "Con la matriz dirigida a φ = 40°, e = 0°, ¿a cuáles de 125, 250 y 1000 Hz la excursión p95 para 1 Pa supera "
     "Xmax? Da también la excursión p95 a 125 Hz en mm.",
     {"frecuencias_que_superan_hz": "eq", "excursion_125_mm": "rel:1e-3"}),
    ("E8", "evaluacion",
     "Calcula la trayectoria completa de la matriz a 1 kHz. ¿Qué segmento tiene la mayor desviación de dirección "
     "y cuántos grados vale? ¿Cuál es el contraste mediano mínimo en toda la trayectoria?",
     {"segmento": "txt", "dif_max_deg": "abs:1e-3", "contraste_p50_min_db": "abs:1e-3"}),
    ("E9", "evaluacion",
     "En los diseños con dispersión entre unidades, ¿qué parámetro es una decisión de diseño y no una medición, con "
     "qué valor en %, y qué bloqueo documenta que las otras dispersiones no están verificadas?",
     {"parametro": "txt", "valor_pct": "abs:1e-6", "bloqueo": "txt"}),
    ("E10", "evaluacion",
     "Simula un altavoz paramétrico con Re = 6 Ω, Bl = 4 T·m, Mms = 5 g, Cms = 0,5 mm/N, Rms = 1 N·s/m y "
     "Sd = 50 cm², en pantalla, a 2,83 V y 1 m. ¿Cuánto valen fs, Qts y el nivel a 1 kHz?",
     {"fs_hz": "rel:1e-3", "qts": "rel:1e-3", "spl_1khz_db": "abs:0.05"}),
    ("E11", "evaluacion",
     "Calcula la trayectoria completa de la matriz a 1 kHz. ¿Cómo se llama el segmento con la mayor desviación de "
     "dirección y cuántos grados vale, con 3 decimales? ¿Cuál es el contraste mediano mínimo en toda la "
     "trayectoria, en dB con 3 decimales?",
     {"segmento_nombre": "txt", "dif_max_deg": "abs:1e-3", "contraste_p50_min_db": "abs:1e-3"}),
    ("R1", "reservada",
     "Simula el Peerless TA6FD00-04 en pantalla a 2,83 V sin caja ni tubo. ¿Supera su Xmax? ¿Cuál es la excursión "
     "máxima en mm y a qué frecuencia?",
     {"supera_xmax": "eq", "excursion_max_mm": "rel:1e-3", "f_excursion_max_hz": "rel:1e-3"}),
    ("R2", "reservada",
     "Diseña un arreglo lineal de 8 altavoces separados 60 mm con el método de Tikhonov y la semilla de los bancos "
     "publicados. ¿Desde qué frecuencia hay aliasing espacial y cuál es el contraste mediano mínimo y en qué tercio?",
     {"f_alias_hz": "rel:1e-3", "contraste_min_db": "abs:0.01", "f_min_hz": "abs:0.01"}),
    ("R3", "reservada",
     "Dirige la matriz 8 × 8 a φ = −20°, e = 0° a 4000 Hz. ¿En qué azimut aparece el lóbulo de rejilla más fuerte, "
     "con qué nivel respecto de la zona brillante y qué correlación tiene H entre esa dirección y la pedida?",
     {"phi_lobulo_deg": "abs:0.1", "nivel_db": "abs:0.05", "correlacion": "abs:1e-3"}),
]


def referencias() -> dict:
    """Respuestas esperadas, con las funciones del servidor (las mismas que sirve tools/call)."""
    from electroacoustic_simulator.mcp_server import herramientas as h

    warnings.simplefilter("ignore")
    ref = {}
    a, b = h.simular_altavoz(caja=h.Caja(profundidad_mm=150)), h.simular_altavoz(caja=h.Caja(profundidad_mm=100))
    ref["E1"] = {"qtc": a.caja.qtc, "fc_hz": a.caja.fc_hz, "baja_qtc": b.caja.qtc - a.caja.qtc}
    pub = h.consultar_resultados("caja_cerrada", "detallado").datos["unidad"]
    ok = sorted((u for u in pub if u["lado_m"] == 0.089 and u["forro"] and u["qtc"] <= 1), key=lambda u: u["profundidad_m"])
    ref["E2"] = {"profundidad_m": ok[0]["profundidad_m"], "qtc": ok[0]["qtc"]}
    d = h.disenar_arreglo(semilla=SEMILLA_PUBLICADA)
    ref["E3"] = {"f_min_hz": d.contraste_p50_db["f_min_hz"], "contraste_min_db": d.contraste_p50_db["min"],
                 "supera_xmax": d.supera_xmax}

    def c1k(x):
        return next(b.contraste_db["p50"] for b in x.bandas if b.f_hz == 1000)

    s5, s30 = c1k(h.disenar_arreglo(sigma_bl_pct=5)), c1k(h.disenar_arreglo())
    ref["E4"] = {"contraste_sigma5_db": s5, "contraste_sigma30_6_db": s30, "perdida_db": s5 - s30}
    f200, f250 = h.disenar_fir().entrada_maxima, h.disenar_fir(ecualizar_desde_hz=250).entrada_maxima
    ref["E5"] = {"db_spl_eq200": f200["db_spl"], "f_limitante_eq200_hz": f200["f_limitante_hz"],
                 "db_spl_eq250": f250["db_spl"], "f_limitante_eq250_hz": f250["f_limitante_hz"]}
    m25, m31 = h.disenar_matriz(30, 20, 2500), h.disenar_matriz(30, 20, 3150)
    ref["E6"] = {"f_max_sin_rejilla_hz": m25.rejilla.f_max_sin_rejilla_hz, "n_lobulos_2500": len(m25.rejilla.lobulos),
                 "n_lobulos_3150": len(m31.rejilla.lobulos), "phi_lobulo_mas_fuerte_3150_deg": m31.rejilla.lobulos[0].phi_deg}
    ms = {f: h.disenar_matriz(40, 0, f) for f in (125, 250, 1000)}
    ref["E7"] = {"frecuencias_que_superan_hz": [f for f, m in ms.items() if m.supera_xmax],
                 "excursion_125_mm": ms[125].excursion_p95_mm}
    from acoustic_beamforming.matrix import trayectoria

    cfg, base = h._cfg_matriz()
    res = h._resumen_trayectoria(trayectoria(cfg, base), False)
    seg = max(res["segmentos"], key=lambda s: s["dif_max_deg"])
    ref["E8"] = {"segmento": seg["nombre"], "dif_max_deg": seg["dif_max_deg"],
                 "contraste_p50_min_db": res["contraste_p50_db"]["min"]}
    ref["E11"] = {"segmento_nombre": seg["nombre"], "dif_max_deg": seg["dif_max_deg"],
                  "contraste_p50_min_db": res["contraste_p50_db"]["min"]}
    ref["E9"] = {"parametro": "Bl", "valor_pct": 30.6, "bloqueo": "B2"}
    p = h.ParametrosTS(re_ohm=6, bl_tm=4, mms_g=5, cms_mm_por_n=0.5, rms_ns_por_m=1, sd_cm2=50)
    r = h.simular_altavoz(altavoz="parametrico", parametros_ts=p)
    ref["E10"] = {"fs_hz": r.ts.fs_hz, "qts": r.ts.qts, "spl_1khz_db": r.resumen.spl_1khz_db}
    r = h.simular_altavoz(altavoz="peerless")
    ref["R1"] = {"supera_xmax": r.resumen.supera_xmax, "excursion_max_mm": r.resumen.excursion_max_mm,
                 "f_excursion_max_hz": r.resumen.f_excursion_max_hz}
    d = h.disenar_arreglo(n_fuentes=8, separacion_m=0.06, metodo="tikhonov", semilla=SEMILLA_PUBLICADA)
    ref["R2"] = {"f_alias_hz": d.f_alias_espacial_hz, "contraste_min_db": d.contraste_p50_db["min"],
                 "f_min_hz": d.contraste_p50_db["f_min_hz"]}
    lob = h.disenar_matriz(-20, 0, 4000).rejilla.lobulos[0]
    ref["R3"] = {"phi_lobulo_deg": lob.phi_deg, "nivel_db": lob.nivel_db, "correlacion": lob.correlacion_h}
    return ref


def _norm(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", str(s).lower()) if unicodedata.category(c) != "Mn").strip()


def _num(x):
    if isinstance(x, str):
        x = x.replace(",", ".").strip()
    return float(x)


def calificar(esperado: dict, claves: dict, obtenido: dict | None) -> dict:
    if obtenido is None:
        return {"correcta": False, "detalle": "sin línea JSON final"}
    det = {}
    for k, tol in claves.items():
        e, o = esperado[k], obtenido.get(k)
        try:
            if tol == "eq":
                ok = (sorted(map(_num, o)) == sorted(map(_num, e))) if isinstance(e, list) else (
                    o == e if isinstance(e, bool) else _num(o) == _num(e))
            elif tol == "txt":
                ok = _norm(e) in _norm(o) or _norm(o) in _norm(e) and len(_norm(o)) >= 2
            else:
                kind, v = tol.split(":")
                ok = abs(_num(o) - _num(e)) <= (float(v) if kind == "abs" else float(v) * abs(_num(e)))
        except (TypeError, ValueError):
            ok = False
        det[k] = {"esperado": e, "obtenido": o, "ok": bool(ok)}
    return {"correcta": all(d["ok"] for d in det.values()), "detalle": det}


def _ultima_json(texto: str) -> dict | None:
    for ln in reversed([x.strip().strip("`") for x in texto.strip().splitlines() if x.strip()]):
        m = re.search(r"\{.*\}", ln)
        if m:
            try:
                return json.loads(m.group(0))
            except json.JSONDecodeError:
                continue
    return None


HILOS_BLAS: str | None = None  # OPENBLAS_NUM_THREADS de cada servidor; None = el valor por defecto de la máquina
LIMITE = re.compile(r"hit your .*limit|usage limit|rate limit", re.IGNORECASE)


def correr_una(q, ref: dict, cfg_path: Path) -> dict:
    qid, conj, texto, claves = q
    prompt = f"{texto}\n\n{FIN}{json.dumps(sorted(claves))}."
    cmd = ["claude", "-p", prompt, "--mcp-config", str(cfg_path), "--strict-mcp-config", "--tools", "",
           "--allowedTools", "mcp__eas", "--output-format", "stream-json", "--verbose", "--no-session-persistence"]
    t0 = time.time()
    with tempfile.TemporaryDirectory() as d:
        r = subprocess.run(cmd, capture_output=True, text=True, cwd=d, timeout=1800, check=False)
    dur = time.time() - t0
    llamadas, errores, por_herr, final, usos, textos_error = 0, 0, {}, None, {}, []
    for ln in r.stdout.splitlines():
        try:
            ev = json.loads(ln)
        except json.JSONDecodeError:
            continue
        msg = ev.get("message") or {}
        for c in msg.get("content") or [] if isinstance(msg.get("content"), list) else []:
            if c.get("type") == "tool_use":
                llamadas += 1
                usos[c.get("id")] = (c.get("name", "").split("__")[-1], c.get("input"))
                n = c.get("name", "").split("__")[-1]
                por_herr[n] = por_herr.get(n, 0) + 1
            elif c.get("type") == "tool_result" and c.get("is_error"):
                errores += 1
                cont = c.get("content")
                txt = cont if isinstance(cont, str) else " ".join(x.get("text", "") for x in cont or [])
                herr, args = usos.get(c.get("tool_use_id"), (None, None))
                textos_error.append({"herramienta": herr, "argumentos": args, "texto": txt[:400]})
        if ev.get("type") == "result":
            final = ev
    texto_final = (final or {}).get("result", "") or ""
    if final is None or final.get("is_error") or LIMITE.search(texto_final):
        # el agente no llegó a trabajar (límite de uso, autenticación, fallo del CLI): no cuenta en la precisión
        return {"id": qid, "conjunto": conj, "estado": "no_ejecutada", "correcta": None,
                "detalle": (texto_final or r.stderr[-500:])[-500:], "llamadas": llamadas,
                "llamadas_con_error": errores, "duracion_s": round(dur, 1)}
    u = final.get("usage", {})
    entrada = u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0) + u.get("cache_read_input_tokens", 0)
    nota = calificar(ref[qid], claves, _ultima_json(final.get("result", "")))
    return {"id": qid, "conjunto": conj, "estado": "ejecutada", **nota, "llamadas": llamadas, "llamadas_por_herramienta": por_herr,
            "llamadas_con_error": errores, "errores": textos_error, "turnos": final.get("num_turns"), "tokens_entrada": entrada,
            "tokens_salida": u.get("output_tokens", 0), "coste_usd": final.get("total_cost_usd"),
            "duracion_s": round(dur, 1), "respuesta": final.get("result", "")[-1500:]}


def _repeticiones(conj: str, reps: int, qs: list, todas: list) -> None:
    """Varias corridas por pregunta: precisión por pregunta y dispersión de llamadas y tokens."""
    import statistics

    filas = []
    for q in qs:
        rs = [r for r in todas if r["id"] == q[0]]
        ok = [r for r in rs if r.get("estado") == "ejecutada"]
        ll, te = [r["llamadas"] for r in ok], [r.get("tokens_entrada", 0) for r in ok]
        filas.append({"id": q[0], "corridas": len(ok), "no_ejecutadas": len(rs) - len(ok),
                      "aciertos": sum(bool(r["correcta"]) for r in ok),
                      "llamadas": {"min": min(ll, default=None), "mediana": statistics.median(ll) if ll else None,
                                   "max": max(ll, default=None)},
                      "llamadas_con_error": sum(r["llamadas_con_error"] for r in ok),
                      "tokens_entrada": {"min": min(te, default=None), "mediana": statistics.median(te) if te else None,
                                         "max": max(te, default=None)},
                      "fallos": [{k: v for k, v in r["detalle"].items() if not v["ok"]} for r in ok
                                 if not r["correcta"] and isinstance(r["detalle"], dict)],
                      "corridas_detalle": rs})
    n = sum(f["corridas"] for f in filas)
    resumen = {"conjunto": conj, "fecha": time.strftime("%Y-%m-%d"), "repeticiones": reps, "corridas": n,
               "paralelo": int(sys.argv[sys.argv.index("--paralelo") + 1]) if "--paralelo" in sys.argv else 3,
               "openblas_num_threads": HILOS_BLAS,
               "precision": sum(f["aciertos"] for f in filas) / n if n else None,
               "preguntas_siempre_correctas": sum(f["aciertos"] == f["corridas"] > 0 for f in filas),
               "llamadas_total": sum(r["llamadas"] for r in todas if r.get("estado") == "ejecutada"),
               "llamadas_con_error_total": sum(f["llamadas_con_error"] for f in filas),
               "tokens_entrada_total": sum(r.get("tokens_entrada", 0) for r in todas if r.get("estado") == "ejecutada"),
               "tokens_salida_total": sum(r.get("tokens_salida", 0) for r in todas if r.get("estado") == "ejecutada"),
               "coste_usd_total": round(sum(r.get("coste_usd") or 0 for r in todas), 4),
               "agente": "CLI de Claude Code (claude -p), modelo predeterminado de la cuenta, solo las herramientas "
                         "de este servidor; el identificador del modelo no se registra",
               "preguntas": filas}
    (DIR / f"resultados_{conj}_x{reps}{'_blas' + HILOS_BLAS if HILOS_BLAS else ''}.json").write_text(json.dumps(resumen, indent=2, ensure_ascii=False) + "\n",
                                                        encoding="utf-8")
    for f in filas:
        print(f"{f['id']:4s} {f['aciertos']}/{f['corridas']} llamadas {f['llamadas']} tokens {f['tokens_entrada']}"
              f"{' no ejecutadas ' + str(f['no_ejecutadas']) if f['no_ejecutadas'] else ''}", file=sys.stderr)
    print(f"precisión {resumen['precision']} en {n} corridas", file=sys.stderr)


def main() -> None:
    DIR.mkdir(parents=True, exist_ok=True)
    if len(sys.argv) < 2 or sys.argv[1] not in ("referencias", "correr"):
        sys.exit(__doc__)
    if sys.argv[1] == "referencias":
        ref = referencias()
        (DIR / "referencias.json").write_text(json.dumps(ref, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        preg = [{"id": i, "conjunto": c, "pregunta": t, "claves_y_tolerancias": k} for i, c, t, k in PREGUNTAS]
        (DIR / "preguntas.json").write_text(json.dumps(preg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return
    if shutil.which("claude") is None or shutil.which("electroacoustic-sim-mcp") is None:
        sys.exit("hacen falta el CLI de Claude Code (claude) y electroacoustic-sim-mcp en el PATH")
    ref = json.loads((DIR / "referencias.json").read_text(encoding="utf-8"))
    conj = "reservada" if "--reservadas" in sys.argv else "evaluacion"
    par = int(sys.argv[sys.argv.index("--paralelo") + 1]) if "--paralelo" in sys.argv else 3
    global HILOS_BLAS
    HILOS_BLAS = sys.argv[sys.argv.index("--hilos-blas") + 1] if "--hilos-blas" in sys.argv else None
    with tempfile.TemporaryDirectory() as d:
        cfg = Path(d) / "mcp.json"
        servidor = {"type": "stdio", "command": "electroacoustic-sim-mcp", "args": []}
        if HILOS_BLAS:  # varios servidores a la vez en una máquina: sin esto OpenBLAS sobresuscribe los núcleos
            servidor["env"] = {"OPENBLAS_NUM_THREADS": HILOS_BLAS}
        cfg.write_text(json.dumps({"mcpServers": {"eas": servidor}}), encoding="utf-8")
        qs = [q for q in PREGUNTAS if q[1] == conj]
        previo = {}
        if "--solo" in sys.argv:  # repetir solo estas preguntas y conservar las demás del archivo anterior
            solo = set(sys.argv[sys.argv.index("--solo") + 1].split(","))
            qs = [q for q in qs if q[0] in solo]
            dest = DIR / f"resultados_{conj}.json"
            if dest.exists():
                previo = {r["id"]: r for r in json.loads(dest.read_text(encoding="utf-8"))["preguntas"]}
        if "--repeticiones" in sys.argv:
            reps = int(sys.argv[sys.argv.index("--repeticiones") + 1])
            with ThreadPoolExecutor(par) as ex:
                todas = list(ex.map(lambda q: correr_una(q, ref, cfg), [q for q in qs for _ in range(reps)]))
            return _repeticiones(conj, reps, qs, todas)
        with ThreadPoolExecutor(par) as ex:
            nuevos = {r["id"]: r for r in ex.map(lambda q: correr_una(q, ref, cfg), qs)}
    res = [(nuevos.get(q[0]) or previo[q[0]]) for q in PREGUNTAS if q[1] == conj and (q[0] in nuevos or q[0] in previo)]
    hechas = [r for r in res if r.get("estado", "ejecutada") == "ejecutada"]
    n = len(hechas)
    resumen = {"conjunto": conj, "fecha": time.strftime("%Y-%m-%d"), "n": n,
               "no_ejecutadas": [r["id"] for r in res if r not in hechas],
               "precision": (sum(bool(r["correcta"]) for r in hechas) / n) if n else None,
               "llamadas_total": sum(r["llamadas"] for r in hechas),
               "llamadas_con_error_total": sum(r["llamadas_con_error"] for r in hechas),
               "tokens_entrada_total": sum(r.get("tokens_entrada", 0) for r in hechas),
               "tokens_salida_total": sum(r.get("tokens_salida", 0) for r in hechas),
               "coste_usd_total": round(sum(r.get("coste_usd") or 0 for r in hechas), 4),
               "agente": "CLI de Claude Code (claude -p), modelo predeterminado de la cuenta, solo las herramientas "
                         "de este servidor; el identificador del modelo no se registra",
               "preguntas": res}
    (DIR / f"resultados_{conj}.json").write_text(json.dumps(resumen, indent=2, ensure_ascii=False) + "\n",
                                                 encoding="utf-8")
    for r in res:
        marca = "---" if r.get("estado") == "no_ejecutada" else ("OK " if r["correcta"] else "MAL")
        print(f"{r['id']:4s} {marca} llamadas {r['llamadas']:2d} errores "
              f"{r['llamadas_con_error']} tokens {r.get('tokens_entrada', 0)}+{r.get('tokens_salida', 0)} "
              f"{r['duracion_s']:.0f} s", file=sys.stderr)
    if resumen["precision"] is not None:
        print(f"precisión {resumen['precision']:.0%} en {n}; no ejecutadas: {resumen['no_ejecutadas']}", file=sys.stderr)


if __name__ == "__main__":
    main()
