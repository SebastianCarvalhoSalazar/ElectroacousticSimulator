"""Servidor MCP: paridad de cada herramienta con los JSON publicados, contrato de esquemas y errores.

Cliente MCP en memoria (``mcp.Client``) y, para stdout, un proceso stdio real. Las tolerancias son las de las pruebas
que ya comparan los servicios con lo publicado (``tests/test_core.py`` de este repositorio y
``tests/test_matriz_capitulos.py`` y ``tests/test_matriz_direccion.py`` de AcousticBeamforming); no se aflojan aquí.
"""

from __future__ import annotations

import asyncio
import json
import subprocess
import sys
import textwrap
import time
from pathlib import Path

import numpy as np
import pytest

mcp = pytest.importorskip("mcp", reason="el servidor MCP es del extra [mcp]")
jsonschema = pytest.importorskip("jsonschema")

import acoustic_beamforming
from acoustic_source_modeling.data.loaders import REPO_ROOT as ASM_ROOT

from electroacoustic_simulator.mcp_server import build_server
from electroacoustic_simulator.mcp_server import herramientas as h

ABF_ROOT = Path(acoustic_beamforming.__file__).resolve().parents[2]
SEMILLA_PUBLICADA = 2026 + 306
NOMBRES = ["eas_simular_altavoz", "eas_generar_banco", "eas_disenar_arreglo", "eas_disenar_fir", "eas_disenar_matriz",
           "eas_iniciar_trayectoria", "eas_consultar_trabajo", "eas_consultar_resultados"]
BASE = {"supuestos", "validez", "procedencia", "semilla", "advertencias"}

# Tolerancias (fijadas antes del servidor; mismas que las pruebas de los servicios)
TOL_CAJA_REL = 1e-6  # test_core.py::test_box_matches_published_closed_box_results
TOL_DISENO_ABS_DB = 1e-6  # test_core.py::test_design_matches_published_example
TOL_DISENO_REL = 1e-6
TOL_FIR_ABS = 1e-4  # test_core.py::test_fir_matches_published_example
TOL_FIR_REL = 1e-4
TOL_MATRIZ = 1e-6  # test_matriz_capitulos.py: rtol 1e-6, atol max(1e-9, 1e-6)
TOL_TRAYECTORIA_DB = 1e-6  # test_matriz_direccion.py: TOL_CONTRASTE_DB, TOL_DIF_DEG
TOL_BANCO_REL = 1e-6

SERVIDOR = build_server()


def _sesion(llamadas):
    """Ejecuta [(herramienta, argumentos)] en una sesión en memoria; devuelve las herramientas y los resultados."""

    async def run():
        async with mcp.Client(SERVIDOR) as c:
            tl = (await c.list_tools()).tools
            return tl, [await c.call_tool(n, a) for n, a in llamadas]

    return asyncio.run(run())


def _ok(nombre, args=None):
    tools, (r,) = _sesion([(nombre, args or {})])
    assert not r.is_error, r.content[0].text
    schema = next(t for t in tools if t.name == nombre).output_schema
    jsonschema.validate(r.structured_content, schema)
    assert json.loads(r.content[0].text) == r.structured_content  # el texto es el mismo JSON
    return r.structured_content


def _err(nombre, args):
    _, (r,) = _sesion([(nombre, args)])
    assert r.is_error
    return r.content[0].text


def _abf(*p):
    return json.loads(ABF_ROOT.joinpath(*p).read_text(encoding="utf-8"))


# ---------------------------------------------------------------- contrato


def test_tools_list_order_annotations_and_strict_schemas():
    (t1, _), (t2, _) = _sesion([]), _sesion([])
    assert [t.name for t in t1] == [t.name for t in t2] == NOMBRES  # orden determinista
    for t in t1:
        s = t.input_schema
        assert s["type"] == "object" and s["additionalProperties"] is False, t.name
        for k, p in s["properties"].items():
            assert p.get("description") or "$ref" in json.dumps(p), (t.name, k)
        for d in s.get("$defs", {}).values():
            if d.get("type") == "object":
                assert d.get("additionalProperties") is False, (t.name, d.get("title"))
                assert all(p.get("description") for p in d["properties"].values()), (t.name, d.get("title"))
        assert BASE <= set(t.output_schema["properties"]) and BASE <= set(t.output_schema["required"]), t.name
        if t.name != "eas_iniciar_trayectoria":
            assert s["properties"]["response_format"]["enum"] == ["conciso", "detallado"], t.name
        a = t.annotations
        assert a.destructive_hint is False and a.open_world_hint is False, t.name
        assert (a.read_only_hint, a.idempotent_hint) == ((False, False) if t.name == "eas_iniciar_trayectoria"
                                                         else (True, True)), t.name
        assert t.description and len(t.description) < 900, t.name


def test_input_defaults_are_the_app_defaults():
    p = {t.name: t.input_schema["properties"] for t in _sesion([])[0]}
    alt = p["eas_simular_altavoz"]
    assert (alt["tension_v"]["default"], alt["distancia_m"]["default"], alt["temperatura_c"]["default"]) == (2.83, 1.0, 20.0)
    assert (alt["f_min_hz"]["default"], alt["f_max_hz"]["default"], alt["altavoz"]["default"]) == (10.0, 20000.0, "pc68")
    arr = p["eas_disenar_arreglo"]
    assert {k: arr[k]["default"] for k in ("sigma_bl_pct", "n_arreglos", "n_fuentes", "separacion_m",
                                           "radio_receptores_m", "direccion_brillante_deg", "metodo",
                                           "presion_objetivo_pa", "tension_max_v", "imponer_limites", "semilla")} == {
        "sigma_bl_pct": 30.6, "n_arreglos": 120, "n_fuentes": 16, "separacion_m": 0.089, "radio_receptores_m": 3.0,
        "direccion_brillante_deg": 115, "metodo": "robust", "presion_objetivo_pa": 1.0, "tension_max_v": 0.0,
        "imponer_limites": False, "semilla": 2026}
    fir = p["eas_disenar_fir"]
    assert {k: fir[k]["default"] for k in ("fs_hz", "coeficientes", "ventana", "banda_inferior_hz",
                                           "banda_superior_hz", "ecualizar_desde_hz")} == {
        "fs_hz": 48000, "coeficientes": 2048, "ventana": "tukey", "banda_inferior_hz": 125, "banda_superior_hz": 4000,
        "ecualizar_desde_hz": 200}


def test_every_output_states_assumptions_provenance_and_seed():
    out = _ok("eas_disenar_arreglo")
    assert out["semilla"] == 2026 and out["supuestos"] and out["validez"]
    assert "decisión de diseño" in out["procedencia"]["sigma_bl"] and "no es una dispersión medida" in out["procedencia"]["sigma_bl"]
    assert "sin verificar" in out["procedencia"]["sigma_resto"]
    assert any("no de medición" in s for s in out["supuestos"])
    alt = _ok("eas_simular_altavoz")
    assert alt["semilla"] is None and "ficha técnica" in alt["procedencia"]["xmax"]


def test_concise_is_small_and_detailed_adds_tables():
    for nombre, args, clave in (("eas_simular_altavoz", {}, "curva_tercios"), ("eas_disenar_matriz", {}, "excursion_p95_por_unidad_mm")):
        c, d = _ok(nombre, args), _ok(nombre, {**args, "response_format": "detallado"})
        assert c[clave] is None and d[clave]
        assert len(json.dumps(c)) < 6000
    assert len(_ok("eas_disenar_arreglo")["bandas"]) == 6
    assert len(_ok("eas_disenar_arreglo", {"response_format": "detallado"})["bandas"]) == 16


# ---------------------------------------------------------------- errores


@pytest.mark.parametrize("nombre,args,texto", [
    ("eas_simular_altavoz", {"tension": 2.0}, "Argumentos desconocidos"),
    ("eas_simular_altavoz", {"tension_v": 1000}, "tension_v"),
    ("eas_simular_altavoz", {"altavoz": "parametrico"}, "necesita parametros_ts"),
    ("eas_simular_altavoz", {"parametros_ts": {"re_ohm": 4, "bl_tm": 2, "mms_g": 2, "cms_mm_por_n": 1,
                                               "rms_ns_por_m": 0.5, "sd_cm2": 20}}, "solo vale con altavoz='parametrico'"),
    ("eas_simular_altavoz", {"f_min_hz": 2000, "f_max_hz": 100}, "debe ser menor"),
    ("eas_simular_altavoz", {"caja": {"profundidad_mm": 100, "volumen": 1}}, "volumen"),
    ("eas_simular_altavoz", {"caja": {"ancho_mm": 30}}, "no cabe"),
    ("eas_disenar_arreglo", {"metodo": "pinv", "imponer_limites": True}, "robust' o 'tikhonov"),
    ("eas_disenar_fir", {"banda_inferior_hz": 250, "ecualizar_desde_hz": 200}, "ecualizar_desde_hz"),
    ("eas_disenar_matriz", {"f_hz": 1100}, "f_hz"),
    ("eas_consultar_trabajo", {"id_trabajo": "f" * 32}, "eas_iniciar_trayectoria"),
    ("eas_consultar_trabajo", {"id_trabajo": "x"}, "id_trabajo"),
    ("eas_consultar_resultados", {"tema": "otro"}, "tema"),
])
def test_errors_are_tool_errors_with_actionable_messages(nombre, args, texto):
    assert texto in _err(nombre, args)


# ---------------------------------------------------------------- paridad con lo publicado


@pytest.mark.parametrize("profundidad_mm", [50, 100, 200])
def test_speaker_box_parity_with_published_closed_box(profundidad_mm):
    pub = json.loads((Path(ASM_ROOT) / "docs" / "resultados" / "caja_cerrada.json").read_text(encoding="utf-8"))
    u = next(x for x in pub["unidad"] if x["lado_m"] == 0.089 and x["forro"] and x["profundidad_m"] == profundidad_mm / 1e3)
    out = _ok("eas_simular_altavoz", {"caja": {"profundidad_mm": profundidad_mm}, "response_format": "detallado"})
    c = out["caja"]
    assert c["fc_hz"] == pytest.approx(u["fc_hz"], rel=TOL_CAJA_REL)
    assert c["qtc"] == pytest.approx(u["qtc"], rel=TOL_CAJA_REL)
    assert c["rizado_db"] == pytest.approx(u["rizado_db"], rel=TOL_CAJA_REL)
    assert c["volumen_aire_l"] == pytest.approx(u["volumen_aire_l"], rel=1e-9)
    spl = {p["f_hz"]: p["spl_db"] for p in out["curva_tercios"]}
    for f, s in zip(pub["f_bandas_hz"], u["spl_1m_db"]):
        assert spl[f] == pytest.approx(s, abs=1e-6), f


def test_parametric_speaker_equals_catalog_with_same_parameters():
    from electroacoustic_simulator.presets import PEERLESS

    ts = {"re_ohm": PEERLESS.re, "bl_tm": PEERLESS.bl, "mms_g": PEERLESS.mms * 1e3, "cms_mm_por_n": PEERLESS.cms * 1e3,
          "rms_ns_por_m": PEERLESS.rms, "sd_cm2": PEERLESS.sd * 1e4, "le_mh": PEERLESS.le * 1e3, "xmax_mm": 1.0}
    a = _ok("eas_simular_altavoz", {"altavoz": "peerless", "response_format": "detallado"})
    b = _ok("eas_simular_altavoz", {"altavoz": "parametrico", "parametros_ts": ts, "response_format": "detallado"})
    for pa, pb in zip(a["curva_tercios"], b["curva_tercios"]):
        for k in ("z_mod_ohm", "spl_db", "excursion_mm"):
            assert pb[k] == pytest.approx(pa[k], rel=1e-9)
    assert b["resumen"]["supera_xmax"] == a["resumen"]["supera_xmax"]


def test_bank_parity_with_published_bank():
    from acoustic_beamforming.sources import load_source_bank

    ref = load_source_bank(ABF_ROOT / "data" / "source_banks" / "pc68_sigma_bl_306.npz")
    mu, var = ref.gain_statistics()
    out = _ok("eas_generar_banco", {"semilla": SEMILLA_PUBLICADA, "response_format": "detallado"})
    assert len(out["bandas"]) == ref.f.size
    for b, m, v in zip(out["bandas"], mu, var):
        assert b["ganancia_media_mod"] == pytest.approx(abs(m), rel=TOL_BANCO_REL)
        assert b["desviacion"] == pytest.approx(np.sqrt(v), rel=TOL_BANCO_REL)
    assert out["fraccion_rechazada"] == pytest.approx(ref.metadata["rejected_fraction"], rel=1e-12)


def test_array_design_parity_with_published_example():
    ref = _abf("results", "diseno_pc68", "diseno.json")
    out = _ok("eas_disenar_arreglo", {"semilla": SEMILLA_PUBLICADA, "response_format": "detallado"})
    for mine, theirs in zip(out["bandas"], ref["performance"], strict=True):
        assert mine["f_hz"] == theirs["f_Hz"]
        assert mine["contraste_db"]["p50"] == pytest.approx(theirs["actual"]["AC_dB"]["p50"], abs=TOL_DISENO_ABS_DB)
        assert mine["a_objetivo"]["tension_max_v"] == pytest.approx(theirs["at_target"]["voltage_max_rms"], rel=TOL_DISENO_REL)


def test_array_design_with_enforced_xmax_parity():
    ref = _abf("results", "diseno_pc68_xmax", "diseno.json")
    out = _ok("eas_disenar_arreglo", {"semilla": SEMILLA_PUBLICADA, "imponer_limites": True, "response_format": "detallado"})
    assert out["condiciones"]["xmax_mm"] == pytest.approx(1e3 * ref["limits"]["xmax_m"])
    for mine, theirs in zip(out["bandas"], ref["performance"], strict=True):
        assert mine["nivel_brillante_p50_pa"] == pytest.approx(theirs["actual"]["bright_rms_pa"]["p50"], rel=TOL_DISENO_REL)


def test_fir_parity_with_published_example():
    ref = _abf("results", "fir_pc68", "fir.json")
    out = _ok("eas_disenar_fir", {"semilla": SEMILLA_PUBLICADA, "response_format": "detallado"})
    assert out["apartamiento_del_ideal_db"]["contraste"] == pytest.approx(ref["check_summary"]["max_abs_dAC_dB"], abs=TOL_FIR_ABS)
    assert out["apartamiento_del_ideal_db"]["nivel"] == pytest.approx(ref["check_summary"]["max_abs_dlevel_dB"], abs=TOL_FIR_ABS)
    for mine, theirs in zip(out["tercios"], ref["third_octaves"], strict=True):
        assert mine["contraste_p50_db"] == pytest.approx(theirs["AC_dB"]["p50"], abs=TOL_FIR_ABS)
        assert mine["nivel_brillante_p50_pa"] == pytest.approx(theirs["bright_rms_pa"]["p50"], abs=TOL_FIR_ABS)
    assert out["entrada_maxima"]["pa"] == pytest.approx(ref["max_input"]["pa"], rel=TOL_FIR_REL)
    assert out["entrada_maxima"]["f_limitante_hz"] == ref["max_input"]["limiting_f_Hz"]
    assert out["ecualizacion"]["low_hz"] == ref["eq"]["low_hz"] == 200
    assert out["latencia_ms"] == pytest.approx(ref["fir"]["latency_ms"], rel=1e-12)


def _cerca(a, b):
    if a is None or b is None:  # p. ej. sin ancho a −3 dB definido: debe faltar en los dos
        return a is None and b is None
    return bool(np.isclose(a, b, rtol=TOL_MATRIZ, atol=TOL_MATRIZ))


@pytest.mark.parametrize("f_hz", [250, 1000, 3150])
def test_matrix_parity_with_published_chapters(f_hz):
    pub = _abf("results", "matriz_capitulos", "resumen.json")
    ref, rej = pub["casos"][f"robusto_{f_hz}"], pub["casos"]["rejilla"]
    d = pub["configuracion"]["direccion"]
    out = _ok("eas_disenar_matriz", {"phi_deg": d["phi"], "e_deg": d["e"], "f_hz": f_hz})
    for k in ("p5", "p50", "p95"):
        assert _cerca(out["contraste_db"][k], ref["contraste_dB"][k]), k
    for a, b in (("contraste_nominal_db", "contraste_nominal_dB"), ("excursion_p95_mm", "excursion_p95_mm"),
                 ("xmax_mm", "xmax_mm"), ("p_brillante_sin_escalar_pa", "p_brillante_sin_escalar_Pa"),
                 ("ancho_3db_horizontal_deg", "ancho_3dB_horizontal_deg")):
        assert _cerca(out[a], ref[b]), a
    assert out["supera_xmax"] == ref["supera_xmax"]
    assert all(_cerca(out["pico"][k], ref["pico"][k]) for k in ref["pico"])
    assert _cerca(out["rejilla"]["f_max_sin_rejilla_hz"], rej["f_max_sin_rejilla_Hz"])
    pr = rej["phi_rejilla_deg"][str(f_hz)]
    if pr is None:
        assert out["rejilla"]["lobulos"] == []
    else:
        (lob,) = out["rejilla"]["lobulos"]
        assert _cerca(lob["phi_deg"], pr) and _cerca(lob["e_deg"], d["e"])
        assert _cerca(lob["nivel_db"], ref["nivel_en_rejilla_dB"])
        assert _cerca(lob["correlacion_h"], ref["correlacion_H_u0_rejilla"])
    assert out["semilla"] == SEMILLA_PUBLICADA


def test_grating_lobes_reduce_to_library_formulas_in_each_plane():
    """La generalización en cosenos directores coincide con steering en e = 0 y, por simetría de la red cuadrada,
    en el plano vertical (φ = 0)."""
    from acoustic_beamforming.steering import (
        direction,
        grating_lobe_deg,
        grating_lobe_free_max_hz,
    )

    d, c = 0.089, 343.2
    for th in (0.0, 15.0, 40.0, -60.0):
        f_lib = grating_lobe_free_max_hz(d, th, c)
        assert h._f_sin_rejilla(direction(th, 0.0), d, c) == pytest.approx(f_lib, rel=1e-12)
        assert h._f_sin_rejilla(direction(0.0, th), d, c) == pytest.approx(f_lib, rel=1e-12)
        for f in (1000.0, 2500.0, 3150.0, 4000.0):
            lib = [x for x in (grating_lobe_deg(d, th, f, c, -1), grating_lobe_deg(d, th, f, c, 1)) if x is not None]
            mine = [float(-np.degrees(np.arcsin(u[0]))) for o, u in h._lobulos_rejilla(direction(th, 0.0), d, f, c)
                    if o[1] == 0]
            assert sorted(mine) == pytest.approx(sorted(lib), abs=1e-9)
            assert (f > f_lib) == bool(h._lobulos_rejilla(direction(th, 0.0), d, f, c))


def test_trajectory_job_parity_with_published_summary():
    ref = _abf("results", "matriz_8x8", "resumen.json")

    async def run():
        async with mcp.Client(SERVIDOR) as c:
            a = (await c.call_tool("eas_iniciar_trayectoria", {})).structured_content
            b = (await c.call_tool("eas_iniciar_trayectoria", {})).structured_content
            assert a["id_trabajo"] == b["id_trabajo"] and a["estado"] in ("en_curso", "completado")
            t0 = time.time()
            while True:
                r = await c.call_tool("eas_consultar_trabajo", {"id_trabajo": a["id_trabajo"], "esperar_s": 0,
                                                                "response_format": "detallado"})
                if r.structured_content["estado"] != "en_curso" or time.time() - t0 > 300:
                    return r
                await asyncio.sleep(1.0)

    r = asyncio.run(run())
    out = r.structured_content
    assert out["estado"] == "completado", out["error"]
    res = out["resultado"]
    assert res["n_instantes"] == ref["n_instantes"] == 1080
    for k in ("min", "max"):
        assert res["contraste_p50_db"][k] == pytest.approx(ref["contraste_p50_dB"][k], abs=TOL_TRAYECTORIA_DB)
    assert res["contraste_p5_min_db"] == pytest.approx(ref["contraste_p5_min_dB"], abs=TOL_TRAYECTORIA_DB)
    for k in ("mediana", "p95", "max"):
        assert res["dif_deg"][k] == pytest.approx(ref["dif_deg"][k], abs=TOL_TRAYECTORIA_DB)
    assert sum(s["n"] for s in res["segmentos"]) == 1080 and len(res["serie_cada_30"]) == 36


@pytest.mark.parametrize("tema", ["supuestos", "caja_cerrada", "arreglo_lineal", "fir", "matriz_8x8", "matriz_capitulos"])
def test_published_results_are_read_verbatim(tema):
    out = _ok("eas_consultar_resultados", {"tema": tema})
    assert out["archivo"] and out["commit"] and out["supuestos"]
    d = out["datos"]
    if tema == "matriz_8x8":
        ref = _abf("results", "matriz_8x8", "resumen.json")
        assert d["contraste_p50_dB"] == ref["contraste_p50_dB"] and d["banco_sha256"] == ref["banco_sha256"]
    elif tema == "fir":
        assert d["check_summary"] == _abf("results", "fir_pc68", "fir.json")["check_summary"]
    elif tema == "supuestos":
        assert any("B2" in x for x in d["Bloqueos abiertos"]) and d["modelos"]
    elif tema == "caja_cerrada":
        assert {u["profundidad_m"] for u in d["unidad"]} >= {0.05, 0.1, 0.2}


# ---------------------------------------------------------------- stdio


def test_stdio_stdout_carries_only_protocol_messages(tmp_path):
    """Un proceso stdio real: todo lo que el servidor escribe en stdout es JSON-RPC; los avisos van a stderr."""
    from mcp import StdioServerParameters

    copia = tmp_path / "stdout.jsonl"
    tee = tmp_path / "tee.py"
    tee.write_text(textwrap.dedent(f"""
        import subprocess, sys, threading
        p = subprocess.Popen([sys.executable, "-m", "electroacoustic_simulator.mcp_server"], stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE)
        def entrada():
            for b in iter(lambda: sys.stdin.buffer.readline(), b""):
                p.stdin.write(b); p.stdin.flush()
            p.stdin.close()
        threading.Thread(target=entrada, daemon=True).start()
        with open({str(copia)!r}, "wb") as f:
            for b in iter(p.stdout.readline, b""):
                f.write(b); f.flush(); sys.stdout.buffer.write(b); sys.stdout.buffer.flush()
        sys.exit(p.wait())
    """), encoding="utf-8")

    async def run():
        async with mcp.Client(StdioServerParameters(command=sys.executable, args=[str(tee)])) as c:
            names = [t.name for t in (await c.list_tools()).tools]
            r = await c.call_tool("eas_simular_altavoz", {"caja": {"profundidad_mm": 100}})
            e = await c.call_tool("eas_simular_altavoz", {"zz": 1})
            return names, r, e

    names, r, e = asyncio.run(run())
    assert names == NOMBRES and not r.is_error and e.is_error
    lineas = [x for x in copia.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert lineas and all(json.loads(x).get("jsonrpc") == "2.0" for x in lineas)


def test_console_script_reports_missing_sdk_cleanly():
    code = ("import sys; sys.modules['mcp'] = None; "
            "from electroacoustic_simulator.mcp_server import main; raise SystemExit(main())")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=False)
    assert r.returncode == 2 and r.stdout == "" and "[mcp]" in r.stderr


def test_job_query_waits_for_completion_instead_of_forcing_polling():
    """Con la espera por defecto (30 s) una sola consulta basta para un trabajo de ~10–15 s; con esperar_s = 0
    responde enseguida. Corrige las 23 consultas seguidas que hizo un agente en la evaluación (docs/mcp/)."""

    async def run():
        async with mcp.Client(SERVIDOR) as c:
            a = (await c.call_tool("eas_iniciar_trayectoria", {"f_hz": 500})).structured_content
            t0 = time.time()
            r0 = (await c.call_tool("eas_consultar_trabajo", {"id_trabajo": a["id_trabajo"], "esperar_s": 0})).structured_content
            t_inmediato = time.time() - t0
            llamadas = 1
            while True:
                r = (await c.call_tool("eas_consultar_trabajo", {"id_trabajo": a["id_trabajo"]})).structured_content
                llamadas += 1
                if r["estado"] != "en_curso" or llamadas > 5:
                    return r0, t_inmediato, r, llamadas

    r0, t_inmediato, r, llamadas = asyncio.run(run())
    assert r0["estado"] == "en_curso" and t_inmediato < 2.0
    assert r["estado"] == "completado" and llamadas == 2
