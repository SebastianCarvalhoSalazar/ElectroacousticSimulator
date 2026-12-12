"""Animación 2D (electroacoustic_simulator.animacion.campo): las cifras de results/animacion/etapas.json
y las que cita el README coinciden con los resultados publicados de AcousticBeamforming, y el Xmax y el
radio del altavoz coinciden con la ficha técnica del catálogo de AcousticSourceModeling."""

import csv
import json
import math
from pathlib import Path

import acoustic_beamforming
import pytest
from acoustic_source_modeling.data.loaders import REPO_ROOT as ASM_ROOT

ROOT = Path(__file__).resolve().parents[1]
ABF_ROOT = Path(acoustic_beamforming.__file__).resolve().parents[2]
ETAPAS = ROOT / "results" / "animacion" / "etapas.json"


def _abf(*p):
    return json.loads(ABF_ROOT.joinpath(*p).read_text(encoding="utf-8"))


def _pc68():
    with open(ASM_ROOT / "data" / "external" / "catalogo_2a4.csv", encoding="utf-8", newline="") as f:
        return next(row for row in csv.DictReader(f) if row["id"] == "dayton_pc68-4")


def test_xmax_y_radio_de_la_ficha_tecnica():
    """El Xmax que usa la animación (ejemplo publicado de AcousticBeamforming) es el de la ficha del
    fabricante, y el radio de pistón del diseño reproduce el Sd de la ficha."""
    ficha = _pc68()
    xmax = _abf("examples", "diseno_pc68_xmax.json")["limits"]["xmax_m"]
    assert math.isclose(xmax, float(ficha["xmax_mm"]) / 1000, rel_tol=1e-9)
    a = _abf("results", "diseno_pc68", "diseno.json")["radius_m"]
    assert math.isclose(math.pi * a**2, float(ficha["sd_cm2"]) * 1e-4, rel_tol=5e-3)


def test_etapas_coinciden_con_resultados_publicados():
    """Diseño de ejemplo, comparación de métodos, Xmax a 125 Hz, intervalo sobre σ_Bl y FIR."""
    e = json.loads(ETAPAS.read_text(encoding="utf-8"))
    st = {s["key"]: s for s in e["stages"]}
    d = _abf("results", "diseno_pc68", "diseno.json")
    x = _abf("results", "diseno_pc68_xmax", "diseno.json")
    i = d["f_Hz"].index(1000.0)
    pairs = [(st["pinv_nominal"]["AC_dB"]["p50"], d["comparison"]["pinv"][i]["nominal"]["AC_dB"]),
             (st["pinv_real"]["AC_dB"]["p50"], d["comparison"]["pinv"][i]["actual"]["AC_dB"]["p50"]),
             (st["tikhonov_real"]["AC_dB"]["p50"], d["comparison"]["tikhonov"][i]["actual"]["AC_dB"]["p50"]),
             (st["robust_real"]["AC_dB"]["p50"], d["performance"][i]["actual"]["AC_dB"]["p50"]),
             (st["xmax_125"]["AC_dB"]["p50"], x["performance"][0]["actual"]["AC_dB"]["p50"]),
             (st["xmax_125"]["bright_rms_pa_p50"], x["performance"][0]["actual"]["bright_rms_pa"]["p50"])]
    by = d["performance"][i]["sigma_interval"]["by_bank"]
    pairs += [(st[f"sigma_{s}"]["AC_dB"]["p50"], by[f"pc68_sigma_bl_{s}"]["AC_dB_p50"]) for s in ("020", "050", "100")]
    pairs.append((st["sigma_306"]["AC_dB"]["p50"], by["diseño"]["AC_dB_p50"]))
    for a, b in pairs:
        assert math.isclose(a, b, rel_tol=1e-6, abs_tol=1e-9), (a, b)
    ora = _abf("results", "robustez_oraculo.json")["oracle"]["pc68_sigma_bl_306"]["1000.0"]
    assert math.isclose(e["beta_oraculo"], ora["tikhonov_oracle_beta"])
    # etapas 8 y 9: mismos FIR y ecualización que results/fir_pc68 (filtros publicados)
    fir = _abf("results", "fir_pc68", "fir.json")
    lv = [(b["fc_Hz"], b["bright_rms_pa"]["p50"]) for b in fir["third_octaves"]]
    assert len(st["fir_eq"]["level_third_eq"]) == len(lv)
    for (fa, a), (fb, b) in zip(st["fir_eq"]["level_third_eq"], lv):
        assert fa == fb and math.isclose(a, b, rel_tol=1e-6)
    assert math.isclose(st["fir_eq"]["max_input_pa"]["fir_eq"], fir["max_input"]["pa"], rel_tol=1e-6)
    assert math.isclose(st["fir_eq"]["eq_max_boost_dB"], fir["eq"]["max_boost_dB"], rel_tol=1e-6)
    assert st["fir"]["fir_max_abs_dAC_dB"] < 0.05 and st["fir_eq"]["eq_max_abs_dAC_dB"] < 0.05
    assert e["fir"]["fir_eq"]["pulse_err_p50"] < e["fir"]["fir"]["pulse_err_p50"]


def test_readme_cita_las_cifras_de_las_etapas():
    e = json.loads(ETAPAS.read_text(encoding="utf-8"))
    st = {s["key"]: s for s in e["stages"]}
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    ratio = 20 * math.log10(st["pinv_real"]["q_norm_1pa"] / st["robust_real"]["q_norm_1pa"])
    expected = [f"up to {max(st['pinv_nominal']['drive_db']):.0f} dB above plain radiation",
                f"about {ratio:.0f} dB less",
                f"equivalent to β ≈ {e['beta_equivalente_robusto']:.3f}",
                f"{100 * e['fir']['fir']['pulse_err_p50']:.0f} % to {100 * e['fir']['fir_eq']['pulse_err_p50']:.0f} %"]
    missing = [t for t in expected if t not in readme]
    assert not missing, f"el README no cita: {missing}"


@pytest.mark.parametrize("ruta", ["results/animacion/campo.mp4", "results/animacion_pro/campo_pro.mp4",
                                  "results/animacion_pro/vista_previa.gif",
                                  "results/animacion_pro/campo_pro_en.mp4",
                                  "results/animacion_matriz/haz_matriz.mp4",
                                  "results/animacion_matriz/haz_matriz_en.mp4",
                                  "results/animacion_matriz/vista_previa.gif"])
def test_videos_publicados_existen(ruta):
    assert (ROOT / ruta).is_file() and (ROOT / ruta).stat().st_size > 0


def test_readme_enlaza_archivos_que_existen():
    """Cada enlace o imagen relativa del README (videos, vistas previas, capturas, documentos) apunta a un archivo
    del repositorio."""
    import re
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    rutas = set(re.findall(r'\]\(((?!https?:|#)[^)\s]+)\)', readme)) | set(re.findall(r'(?:src|href)="((?!https?:|#)[^"]+)"', readme))
    faltan = sorted(r for r in rutas if not (ROOT / r.split("#")[0]).exists())
    assert rutas and not faltan, f"el README enlaza archivos que no existen: {faltan}"
