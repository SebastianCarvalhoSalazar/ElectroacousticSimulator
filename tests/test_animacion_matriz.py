"""Animación v3 de la matriz 8 × 8 (electroacoustic_simulator.animacion.matriz): lo que se ve sale de lo publicado.

(a) Cifras en pantalla, en español y en inglés: los manifiestos ``results/animacion_matriz/textos{,_en}.json`` son
    los que escribe el código actual y cada cifra de «Qué está pasando», de las cifras destacadas y de la excursión
    coincide con un cálculo independiente sobre ``results/matriz_capitulos/`` y ``results/matriz_8x8/`` de
    AcousticBeamforming y el banco; ambos idiomas dicen las mismas cifras; ninguna frase pasa de 15 palabras; hay
    algo nuevo al menos cada 3 s; el lienzo escribe exactamente esos textos.
(b) Campos: planos de presión instantánea (semidiscos polares, sin dato a menos de 15 cm de cualquier altavoz), cúpula
    de nivel y conos coinciden con ``propagation.baffled_piston`` y las ganancias del banco en puntos de control; el
    cambio de unidades idénticas a reales de la sección 5 y la estela de la apertura son los publicados; los planos y la cúpula se leen además de vuelta desde los píxeles del
    fotograma publicado (inversión de la tabla de colores). Se comprueban el signo de φ en la escena y en el panel de
    fasores, que la dirección pedida (y el lóbulo de rejilla) caen en la mitad visible de la cúpula, el encuadre en
    la zona segura y el formato de los videos.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import acoustic_beamforming
import numpy as np
import pytest
from acoustic_beamforming.propagation import baffled_piston
from acoustic_beamforming.sources import load_source_bank
# acoustic_beamforming.steering y los resultados de la matriz están en master de AcousticBeamforming desde el PR #10
# (43ec4e6). Con una versión anterior el módulo se omite en vez de fallar al importarse.
pytest.importorskip("acoustic_beamforming.steering", reason="AcousticBeamforming sin el módulo steering")
from acoustic_beamforming.steering import bright_cap, direction  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
ABF = Path(acoustic_beamforming.__file__).resolve().parents[2]
RES = ABF / "results" / "matriz_8x8"
RES_CAP = ABF / "results" / "matriz_capitulos"
CFG = ABF / "examples" / "matriz_8x8.json"
CFG_CAP = ABF / "examples" / "matriz_capitulos.json"
OUT = ROOT / "results" / "animacion_matriz"
LANGS = ("es", "en")

pytestmark = pytest.mark.skipif(not (RES_CAP / "casos.npz").exists() or not (RES / "direcciones.npz").exists(),
                                reason="faltan los resultados publicados de la matriz en AcousticBeamforming")


def _requiere_render():
    """render.py y escena3d.py necesitan el extra «animacion» (matplotlib, Pillow, colorcet, PyVista); el CI instala
    solo «dev», como en test_animacion_arreglo.py, así que estos tests se omiten allí y corren donde está el extra."""
    for m in ("matplotlib", "PIL", "colorcet", "pyvista"):
        pytest.importorskip(m)


def _n(x, nd, lang):
    """Formato independiente del de la animación: redondeo, signo menos tipográfico y separador decimal."""
    x = round(float(x), nd) + 0.0
    s = f"{x:.{nd}f}".replace("-", "−")
    return s.replace(".", ",") if lang == "es" else s


@pytest.fixture(scope="module")
def pub():
    """Resultados publicados y banco, leídos sin pasar por el módulo de la animación."""
    cfg = json.loads(CFG.read_text(encoding="utf-8"))
    cfg_cap = json.loads(CFG_CAP.read_text(encoding="utf-8"))
    rs = json.loads((RES / "resumen.json").read_text(encoding="utf-8"))
    cap = json.loads((RES_CAP / "resumen.json").read_text(encoding="utf-8"))
    r = dict(np.load(RES / "direcciones.npz"))
    q = dict(np.load(RES_CAP / "casos.npz"))
    bank = load_source_bank((CFG.parent / cfg["banco"]).resolve())
    air = bank.metadata["air"]

    def H(pos, rec, f):
        return baffled_piston(pos, rec, f, bank.radius, c=air["c"], rho=air["rho"])

    def g(f):
        return bank.gains[cfg["arreglo_dibujado"], :, bank.freq_index(f)]
    return dict(cfg=cfg, cfg_cap=cfg_cap, rs=rs, cap=cap, r=r, q=q, bank=bank, H=H, g=g, c=float(air["c"]))


@pytest.fixture(scope="module")
def D():
    from electroacoustic_simulator.animacion.matriz.datos import Datos
    return Datos()


@pytest.fixture(scope="module")
def man():
    out = {}
    for lang in LANGS:
        p = OUT / ("textos.json" if lang == "es" else "textos_en.json")
        if not p.exists():
            pytest.skip(f"falta {p.name} (python -m electroacoustic_simulator.animacion.matriz.render --storyboard)")
        out[lang] = json.loads(p.read_text(encoding="utf-8"))
    return out


def _paso(man, lang, cid, paso=0):
    c = next(c for c in man[lang]["capitulos"] if c["cid"] == cid)
    return c["textos"][paso]


# --------------------------------------------------------------------------- (a) cifras en pantalla
def _eventos(man, lang, cid):
    return next(c for c in man[lang]["capitulos"] if c["cid"] == cid)["eventos"]


def _texto(man, lang, cid):
    """Todo lo que el capítulo dice: frases de «Qué está pasando» y cifras destacadas (valor, rótulo, líneas)."""
    out = []
    for ev in _eventos(man, lang, cid):
        out.append(ev["frase"])
        h = ev["hero"]
        if isinstance(h, dict):
            out += [h["valor"], h["etiqueta"], *h["lineas"]]
    return " | ".join(out)


@pytest.mark.parametrize("lang", LANGS)
def test_manifiesto_es_el_del_codigo(man, D, lang):
    """Todo el manifiesto sale del código y de los resultados publicados. La procedencia (commit del checkout de
    AcousticBeamforming) queda fuera de la igualdad: cambia con cada commit de ese repositorio aunque los
    resultados no cambien; test_procedencia_registrada la comprueba."""
    _requiere_render()
    from electroacoustic_simulator.animacion.matriz.render import manifiesto
    nuevo = json.loads(json.dumps(manifiesto(D, lang), ensure_ascii=False))
    assert {k: v for k, v in man[lang].items() if k != "procedencia"} == \
        {k: v for k, v in nuevo.items() if k != "procedencia"}


def test_procedencia_registrada(man, pub):
    """El manifiesto registra el commit de AcousticBeamforming (árbol limpio) y el banco de los resultados."""
    for lang in LANGS:
        pr = man[lang]["procedencia"]
        assert pr["banco_sha256"] == pub["rs"]["banco_sha256"] == pub["cap"]["banco_sha256"]
        assert re.fullmatch(r"[0-9a-f]{40}", pr["acoustic_beamforming_commit"] or "")
        assert pr["acoustic_beamforming_limpio"] is True


def test_duraciones_y_ritmo(man):
    """Duración total y de cada capítulo; algo nuevo al menos cada 3 s (frases), salvo en el capítulo 7, donde la
    dirección pedida y su cifra cambian en cada cuadro."""
    from electroacoustic_simulator.animacion.matriz import guion as gu
    assert gu.DURACION == pytest.approx(92.0)
    dur = {"gancho": 6, "problema": 6, "piston": 6, "superposicion": 10, "limites": 10.5, "reales": 10,
           "robusto": 6, "direccion": 31.5, "resumen": 6}
    assert {c.cid: c.duracion for c in gu.CAPITULOS} == dur
    for c in gu.CAPITULOS:
        assert sum(c.pasos) == pytest.approx(c.duracion)
    for lang in LANGS:
        for c in man[lang]["capitulos"]:
            ts = [ev["t"] for ev in c["eventos"]]
            assert ts == sorted(ts) and all(0 <= t < c["duracion_s"] for t in ts)
            if c["cid"] in ("gancho", "resumen", "direccion"):
                continue
            assert ts[0] == 0.0
            assert max(np.diff(ts + [c["duracion_s"]])) <= 3.0 + 1e-9, c["cid"]
    # el cambio de paso coincide con un evento que retira la cifra anterior (otro estado)
    for c in gu.CAPITULOS:
        if c.cid in ("superposicion", "reales"):
            ev = {e["t"]: e for e in _eventos(man, "es", c.cid)}
            assert ev[c.pasos[0]]["hero"] is None


@pytest.mark.parametrize("lang", LANGS)
def test_cifras_de_los_capitulos(man, pub, lang):
    cap, cfg, cfg_cap = pub["cap"]["casos"], pub["cfg"], pub["cfg_cap"]
    tx = lambda cid: _texto(man, lang, cid)

    def ac(m):
        a = m["contraste_dB"]
        return (f"{_n(a['p50'], 1, lang)} dB", f"{_n(a['p5'], 1, lang)} – {_n(a['p95'], 1, lang)} dB")
    # zonas
    b, o = cfg["brillante"], cfg["oscura"]
    assert f"{b['n_anillo']} " in tx("problema") and f"{b['radio_anillo_deg']:g}°" in tx("problema")
    assert f"{o['exclusion_deg']:g}°" in tx("problema")
    # pistón
    m = cap["piston"]
    assert np.isclose(m["ka"], 2 * np.pi * m["f_Hz"] / pub["c"] * pub["bank"].radius, rtol=1e-6)
    assert m["ka"] < 0.5
    assert f"ka = {_n(m['ka'], 2, lang)}" in tx("piston")
    assert f"{_n(m['nivel_rel_eje_dB']['90'], 2, lang)} dB" in tx("piston")
    assert f"{_n(-m['nivel_rel_eje_dB']['90'], 2, lang)} dB" in tx("piston")
    # superposición: contraste mediano, p5–p95 de los arreglos de evaluación y ancho a −3 dB
    for caso in ("en_fase", "retardo_suma"):
        a50, rng = ac(cap[caso])
        assert a50 in tx("superposicion") and rng in tx("superposicion"), caso
        assert f"{_n(cap[caso]['ancho_3dB_horizontal_deg'], 0, lang)}°" in tx("superposicion")
    # límites
    f0, f1, f2 = cfg_cap["frecuencias_Hz"]
    d = cfg["matriz"]["separacion_m"]
    assert f"λ = {_n(pub['c'] / f0, 2, lang)} m" in tx("limites")
    assert f"({_n(cfg['matriz']['nx'] * d, 2, lang)} m)" in tx("limites")
    assert f"{_n(cap['robusto_250']['pico']['dif_deg'], 0, lang)}°" in tx("limites")
    for caso in ("robusto_250", "robusto_1000"):
        assert ac(cap[caso])[0] in tx("limites"), caso
    assert ac(cap["robusto_1000"])[1] in tx("limites")
    assert f"{_n(cap['robusto_1000']['ancho_3dB_horizontal_deg'], 0, lang)}°" in tx("limites")
    for caso in ("robusto_1000", "robusto_3150"):
        assert f"{_n(cap[caso]['pico']['phi'], 0, lang)}°" in tx("limites")
    assert f"{_n(cap['robusto_3150']['contraste_dB']['p50'], 1, lang)} dB" in tx("limites")
    assert f"{_n(100 * d, 1, lang)} cm" in tx("limites")
    th = np.deg2rad(cfg_cap["direccion"]["phi"])
    fmax = pub["c"] / (d * (1 + abs(np.sin(th))))  # criterio de lóbulos de rejilla, recalculado aquí
    rj = cap["rejilla"]
    assert np.isclose(rj["f_max_sin_rejilla_Hz"], fmax)
    assert f"{_n(fmax / 1000, 2, lang)} kHz" in tx("limites")
    phi_r = np.rad2deg(np.arcsin(np.sin(th) - pub["c"] / f2 / d))
    assert np.isclose(rj["phi_rejilla_deg"][f"{f2:g}"], phi_r)
    assert f"{_n(phi_r, 1, lang)}°" in tx("limites")
    assert abs(cap["robusto_3150"]["pico"]["phi"] - phi_r) < 2.0  # el máximo simulado está en el lóbulo predicho
    assert f"{_n(cap['robusto_3150']['nivel_en_rejilla_dB'], 1, lang)} dB" in tx("limites")
    # unidades reales: dispersión, contraste nominal y con unidades reales, excursión frente a Xmax
    m = cap["sin_robustez"]
    sbl = 100 * pub["bank"].metadata["sigma_rel"]["bl"]
    assert f"{_n(sbl, 1, lang)} %" in tx("reales")
    assert f"{_n(m['contraste_nominal_dB'], 1, lang)} dB" in tx("reales")
    assert ac(m)[0] in tx("reales") and ac(m)[1] in tx("reales")
    assert f" {pub['rs']['n_arreglos_evaluacion']} " in tx("reales")
    assert f"{_n(m['excursion_p95_mm'], 1, lang)} mm" in tx("reales")
    assert f"{_n(m['excursion_p95_mm'] / m['xmax_mm'], 1, lang)} " in tx("reales")
    # robusto
    m = cap["robusto_1000"]
    assert ac(m)[0] in tx("robusto") and ac(m)[1] in tx("robusto")
    assert f"φ {_n(m['pico']['phi'], 0, lang)}°" in tx("robusto")
    assert f"{_n(m['excursion_p95_mm'], 3, lang)} mm" in tx("robusto")
    assert cap["sin_robustez"]["supera_xmax"] and not cap["robusto_1000"]["supera_xmax"]


@pytest.mark.parametrize("lang", LANGS)
def test_excursion(man, pub, lang):
    cap = pub["cap"]["casos"]
    for cid, caso in (("reales", "sin_robustez"), ("robusto", "robusto_1000")):
        _, cifra, comp, supera = man[lang]["excursion"][cid]
        x, xm = cap[caso]["excursion_p95_mm"], cap[caso]["xmax_mm"]
        assert cifra == f"{_n(x, 3 if x < 0.1 else 2, lang)} mm" and supera == (x > xm)
        assert (_n(x / xm, 1, lang) if x > xm else _n(100 * x / xm, 0, lang)) in comp
    assert xm == pytest.approx(2.0)  # Xmax del PC68-4 (hoja de datos)


@pytest.mark.parametrize("lang", LANGS)
def test_cifras_de_la_trayectoria(man, pub, lang):
    """Cada cuadro del capítulo 7: dirección pedida, máximo, diferencia y contraste publicados, sin interpolar."""
    r = pub["r"]
    tr = man[lang]["trayectoria"]
    assert len(tr) == len(r["t"])
    for k, c in enumerate(tr):
        ac = r["contraste"][k]
        assert c["pedida"].endswith(f"φ {_n(r['phi'][k], 1, lang)}°  e {_n(r['e'][k], 1, lang)}°")
        assert c["maximo"].endswith(f"φ {_n(r['pico_phi'][k], 0, lang)}°  e {_n(r['pico_e'][k], 0, lang)}°")
        assert _n(r["dif_deg"][k], 1, lang) + "°" in c["dif"]
        assert c["contraste"].endswith(f"{_n(np.median(ac), 1, lang)} dB")
        assert c["rango"] == f"p5–p95: {_n(np.percentile(ac, 5), 1, lang)} – {_n(np.percentile(ac, 95), 1, lang)} dB"
    # frases del capítulo 7: tramos de la trayectoria publicada y el peor error de apuntado
    txt = _texto(man, lang, "direccion")
    for seg in pub["cfg"]["trayectoria"]:
        for k in ("amplitud", "amplitud_phi", "amplitud_e", "radio"):
            if k in seg:
                assert f"{seg[k]:g}°" in txt
    assert f"{_n(r['dif_deg'].max(), 1, lang)}°" in txt


@pytest.mark.parametrize("lang", LANGS)
def test_cierre(man, pub, lang):
    r, rs, cap = pub["r"], pub["rs"], pub["cap"]["casos"]
    p50 = np.median(r["contraste"], axis=1)
    assert np.isclose(rs["contraste_p50_dB"]["min"], p50.min()) and np.isclose(rs["contraste_p50_dB"]["max"], p50.max())
    assert np.isclose(rs["dif_deg"]["mediana"], np.median(r["dif_deg"])) and np.isclose(rs["dif_deg"]["max"], r["dif_deg"].max())
    c = " ".join(man[lang]["fijos"]["cierre"])
    for s in (f"{_n(p50.min(), 1, lang)}", f"{_n(p50.max(), 1, lang)} dB", f"{_n(np.median(r['dif_deg']), 1, lang)}°",
              f"{_n(r['dif_deg'].max(), 1, lang)}°", f"{_n(cap['sin_robustez']['contraste_dB']['p50'], 1, lang)} dB",
              f"{_n(cap['robusto_1000']['contraste_dB']['p50'], 1, lang)} dB",
              f"{_n(cap['rejilla']['f_max_sin_rejilla_Hz'] / 1000, 2, lang)} kHz"):
        assert s in c, s


def _lineas(m):
    out = []
    for v in m["fijos"].values():
        out += [v] if isinstance(v, str) else list(v)
    for c in m["capitulos"]:
        for t in c["textos"]:
            out += [t["titulo"], t["sub"]]
        for ev in c["eventos"]:
            out.append(ev["frase"])
            if isinstance(ev["hero"], dict):
                out += [ev["hero"]["valor"], ev["hero"]["etiqueta"], *ev["hero"]["lineas"]]
    for v in m["excursion"].values():
        out += [x for x in v if isinstance(x, str)]
    for c in m["trayectoria"]:
        out += list(c.values())
    return [ln for s in out for ln in s.split("\n")]


@pytest.mark.parametrize("lang", LANGS)
def test_textos_breves(man, lang):
    """Cada línea tiene como máximo 15 palabras (sin contar símbolos sueltos como «·», «=» o «<»)."""
    for ln in _lineas(man[lang]):
        assert sum(any(ch.isalnum() for ch in w) for w in ln.split()) <= 15, ln


def test_mismas_cifras_en_ambos_idiomas(man):
    num = re.compile(r"−?\d+(?:[.,]\d+)?")
    a, b = _lineas(man["es"]), _lineas(man["en"])
    assert len(a) == len(b)
    for es, en in zip(a, b):
        assert [x.replace(",", ".") for x in num.findall(es)] == num.findall(en), (es, en)


# --------------------------------------------------------------------------- (b) campos frente al modelo
def _estado_indep(pub, cid, paso, k=None, n_reales=64):
    """U, f, posiciones y u0 de un paso, desde lo publicado (sin el módulo de la animación)."""
    cap, cfg_cap, r = pub["cap"]["casos"], pub["cfg_cap"], pub["r"]
    pos = r["posiciones"]
    if cid in ("direccion", "gancho"):
        f = pub["cfg"]["f_Hz"]
        return pos, f, r["q"][k] * pub["g"](f), direction(r["phi"][k], r["e"][k])
    u_cap = direction(cfg_cap["direccion"]["phi"], cfg_cap["direccion"]["e"])
    if cid == "piston":
        return np.zeros((1, 3)), cap["piston"]["f_Hz"], pub["q"]["piston"].astype(complex), u_cap
    caso = {"superposicion": ("en_fase", "retardo_suma")[min(paso, 1)], "reales": "sin_robustez",
            "robusto": "robusto_1000", "limites": f"robusto_{cfg_cap['frecuencias_Hz'][paso]:g}"}[cid]
    m = cap[caso]
    f = m["f_Hz"]
    u0 = direction(m.get("phi", cfg_cap["direccion"]["phi"]), m.get("e", cfg_cap["direccion"]["e"]))
    q = pub["q"][caso]
    g = pub["g"](f)
    if cid == "reales":  # g = 1 salvo en las n_reales primeras unidades de una permutación fija (semilla 0)
        gm = np.ones(len(q), complex)
        sel = np.random.default_rng(0).permutation(len(q))[:(0 if paso == 0 else n_reales)]
        gm[sel] = g[sel]
        return pos, f, q * gm, u0
    return pos, f, q * g, u0


CONTROL = [("gancho", 0, 2.5), ("piston", 0, 5.0), ("superposicion", 0, 3.5), ("superposicion", 1, 8.5),
           ("limites", 2, 9.5), ("reales", 0, 1.5), ("reales", 1, 3.7), ("reales", 1, 8.0), ("robusto", 0, 5.0),
           ("direccion", 0, 4.37), ("direccion", 0, 21.0)]


@pytest.mark.parametrize("cid,paso,tc", CONTROL)
def test_campos_iguales_al_modelo(D, pub, cid, paso, tc):
    from electroacoustic_simulator.animacion.matriz import guion as gu
    from electroacoustic_simulator.animacion.matriz.datos import (
        BORDE_SUAVE,
        CICLO_S,
        D_MIN_ALTAVOZ,
    )
    t = gu.inicio(cid) + tc
    it = gu.instante(t)
    assert (it.cap.cid, it.paso) == (cid, paso)
    est = gu.estado(D, it)
    k = est.extra.get("k")
    if cid == "direccion":
        assert k == gu.K_DIRECCION + int(round(tc * D.fps))
    if cid == "gancho":
        assert k == gu.K_GANCHO + int(round(tc * D.fps))
    n = int(np.clip(np.ceil(64 * (it.t_paso / gu.T_CAMBIO)), 0, 64)) if cid == "reales" else 64
    pos, f, U, u0 = _estado_indep(pub, cid, paso, k, n)
    assert np.allclose(est.U, U, rtol=1e-14, atol=0) and np.allclose(est.pos, pos) and est.f == f
    assert np.allclose(est.u0, u0)
    c = D.fis.campo(est, t)
    H, R = pub["H"], pub["cfg"]["distancia_m"]
    b = pub["cfg"]["brillante"]
    pb = np.sqrt(np.mean(np.abs(H(pos, R * bright_cap(u0, b["radio_anillo_deg"], b["n_anillo"]), f) @ U) ** 2))
    assert np.isclose(c["pb"], pb, rtol=1e-9)
    # cúpula: nivel a R en direcciones de control de la rejilla de 1°
    rng = np.random.default_rng(int(10 * t))
    paso_deg = pub["cfg"]["mapa"]["paso_deg"]
    for _ in range(20):
        i, j = rng.integers(0, 181, 2)
        u = direction(-90 + j * paso_deg, -90 + i * paso_deg)
        p = (H(pos, R * u[None], f) @ U)[0]
        assert np.isclose(c["dbm"][i, j], 20 * np.log10(abs(p) / pb), atol=1e-6)
    # planos: Re{p e^{jωt}}·r/R/pb; el plano k contiene u0 y el eje k (a = u0 × z normalizado, b = a × u0)
    a = np.cross(u0, [0, 0, 1.0])
    a /= np.linalg.norm(a)
    ejes = (a, np.cross(a, u0))
    fase = np.exp(2j * np.pi * t / CICLO_S)
    for kk in (0, 1):
        P, Z, A = c["planos"][kk]
        ok = np.isfinite(Z)
        idx = np.argwhere(ok)
        assert len(idx) > 1000
        nrm = np.cross(u0, ejes[kk])
        assert np.allclose(P.reshape(-1, 3) @ nrm, 0, atol=1e-12)  # puntos en el plano {u0, eje}
        assert (P[..., 1] >= 0).all() and np.linalg.norm(P, axis=-1).max() == pytest.approx(R)
        # sin dato a menos de 15 cm de cualquier altavoz; opacidad 0 ahí y 1 desde 17 cm
        dmin = np.full(P.shape[:2], np.inf)
        for xs in pos:
            dmin = np.minimum(dmin, np.linalg.norm(P - xs, axis=-1))
        assert np.array_equal(ok, dmin >= D_MIN_ALTAVOZ)
        assert (A[~ok] == 0).all() and (A[dmin >= D_MIN_ALTAVOZ + BORDE_SUAVE] == 1).all()
        assert ((A >= 0) & (A <= 1)).all()
        for ii, jj in idx[rng.choice(len(idx), 25, replace=False)]:
            x = P[ii, jj]
            rr = np.linalg.norm(x)
            assert np.isclose(Z[ii, jj], np.real((H(pos, x[None], f) @ U)[0] * fase) * rr / R / pb, atol=1e-9)
    # conos: velocidad instantánea relativa al máximo de referencia
    assert np.allclose(c["vel"], np.real(U * fase) / est.umax)


def test_cambio_a_unidades_reales(D):
    """Sección 5: 0 unidades reales en el paso 0; de 0 a 64, sin retroceder, en los primeros T_CAMBIO s del paso 1."""
    from electroacoustic_simulator.animacion.matriz import guion as gu
    t0 = gu.inicio("reales")
    ns = [gu.n_reales(D, gu.instante(t0 + i / 30)) for i in range(10 * 30)]
    paso1 = round(2.5 * 30)
    assert set(ns[:paso1]) == {0}
    assert ns[paso1] == 0 and ns[paso1 + 1] > 0 and all(np.diff(ns) >= 0) and max(ns) == 64
    assert ns[paso1 + int(gu.T_CAMBIO * 30)] == 64


def test_apertura_y_estela(D, pub):
    """Apertura: cuadros consecutivos del círculo publicado; la estela son las direcciones pedidas publicadas de los
    últimos cuadros (nunca anteriores al inicio de la apertura o del capítulo 7) y no existe en otros capítulos."""
    from electroacoustic_simulator.animacion.matriz import guion as gu
    r = pub["r"]
    tray = pub["cfg"]["trayectoria"]
    for t in np.arange(0, 6, 1 / 30):
        it = gu.instante(t)
        k = gu.k_tray(D, it)
        assert tray[int(r["segmento"][k])]["tipo"] == "circulo"
        u = gu.estela(D, it)
        k0 = max(gu.K_GANCHO, k - 35)
        assert np.allclose(u, direction(r["phi"][k0:k + 1], r["e"][k0:k + 1]))
    for cid in ("problema", "superposicion", "reales", "resumen"):
        assert gu.estela(D, gu.instante(gu.inicio(cid) + 1.0)) is None
    u = gu.estela(D, gu.instante(gu.inicio("direccion") + 0.2))
    assert len(u) == round(0.2 * 30) + 1


def test_signo_de_phi_en_la_escena_y_en_los_fasores(D):
    """φ > 0 es −x; desde detrás de la matriz se dibuja a la izquierda en la escena 3D y en el panel de fasores."""
    _requiere_render()
    from electroacoustic_simulator.animacion.matriz import guion as gu
    from electroacoustic_simulator.animacion.matriz import render as rd
    for cid, tc in (("superposicion", 8.5), ("direccion", 2.87)):
        t = gu.inicio(cid) + tc
        it = gu.instante(t)
        est = gu.estado(D, it)
        assert est.phi > 30 and est.u0[0] < 0
        cam = rd.camara(D, t)
        p = rd.proyectar(np.array([[0, 0, 0.0], est.u0 * D.R]), cam["cam"], cam["foco"], rd.VA, rd.aspecto())
        assert gu.vista_trasera(t) and p[1, 0] < p[0, 0]  # la diana, a la izquierda de la matriz
        # el panel de fasores tiene la orientación horizontal de la escena: x de pantalla de cada altavoz
        xs = rd.proyectar(D.pos, cam["cam"], cam["foco"], rd.VA, rd.aspecto())[:, 0]
        trasera = gu.vista_trasera(t)
        xf = D.pos[:, 0] if trasera else -D.pos[:, 0]
        assert np.corrcoef(xs, xf)[0, 1] > 0.99


def test_direccion_pedida_en_la_mitad_visible(D, pub):
    """La cúpula muestra solo su mitad lejana: en cada cuadro, la dirección pedida (y a 3150 Hz el lóbulo de rejilla
    predicho) queda en esa mitad, con margen."""
    _requiere_render()
    from electroacoustic_simulator.animacion.matriz import guion as gu
    from electroacoustic_simulator.animacion.matriz import render as rd
    rj = pub["cap"]["casos"]["rejilla"]["phi_rejilla_deg"][f"{pub['cfg_cap']['frecuencias_Hz'][2]:g}"]
    ur = direction(rj, 0.0)
    for t in rd.tiempos():
        it = gu.instante(t)
        est = gu.estado(D, it)
        u = D.u_cap if est is None else est.u0
        d = rd._dir(*gu.camara_angulos(t))
        assert d @ u < -0.2, t
        if it.cap.cid == "limites" and it.paso == 2:
            assert d @ ur < -0.2, t


def test_encuadre_en_zona_segura(D):
    """La cúpula entera (con su borde) y la matriz caben en la zona segura en todos los cuadros."""
    _requiere_render()
    from electroacoustic_simulator.animacion.matriz import render as rd
    lo, hi, b, tp = rd.ndc_caja(rd.SAFE)
    pts = rd.puntos_encuadre(D.R)
    for t in rd.tiempos()[::5]:
        cam = rd.camara(D, t)
        p = rd.proyectar(pts, cam["cam"], cam["foco"], rd.VA, rd.aspecto())
        tol = 0.01
        assert p[:, 0].min() > lo - tol and p[:, 0].max() < hi + tol, t
        assert p[:, 1].min() > b - tol and p[:, 1].max() < tp + tol, t


# --------------------------------------------------------------------------- píxeles del fotograma publicado
def _lut(cmap):
    return np.asarray(cmap(np.linspace(0, 1, 256)))[:, :3]


def _invertir(rgb, lut, lim, tol=0.03):
    """Píxeles → valor por la entrada más cercana de la tabla; NaN si ningún color de la tabla está cerca."""
    d = np.linalg.norm(rgb[:, None, :] - lut[None], axis=-1)
    j = d.argmin(1)
    v = lim[0] + (lim[1] - lim[0]) * j / 255
    return np.where(d.min(1) < tol, v, np.nan)


def _pix(rd, pts, cam):
    """Puntos 3D → píxel (x, y) del fotograma de 1920 × 1080."""
    x0, y0, x1, y1 = rd.VIEW
    p = rd.proyectar(pts, cam["cam"], cam["foco"], rd.VA, rd.aspecto())
    return x0 + (p[:, 0] + 1) / 2 * (x1 - x0), y0 + (1 - p[:, 1]) / 2 * (y1 - y0)


def test_pixeles_del_plano_y_de_la_cupula(D):
    """Fotograma publicado de «superposicion»: el plano horizontal y la cúpula, leídos píxel a píxel, son el modelo."""
    _requiere_render()
    from PIL import Image

    from electroacoustic_simulator.animacion.matriz import guion as gu
    from electroacoustic_simulator.animacion.matriz import render as rd
    from electroacoustic_simulator.animacion.matriz.datos import (
        CAMPO_LIM,
        CICLO_S,
        DB_MAX,
        DB_MIN,
    )
    from electroacoustic_simulator.animacion.matriz.escena3d import CMAP_DB, CMAP_P
    png = OUT / "fotogramas" / "superposicion.png"
    if not png.exists():
        pytest.skip("falta el fotograma publicado")
    img = np.asarray(Image.open(png).convert("RGB")) / 255.0
    t = rd.t_fotograma("superposicion")
    it = gu.instante(t)
    est = gu.estado(D, it)
    c = D.fis.campo(est, t, planos=False)
    cam = rd.camara(D, t)
    u0 = est.u0
    a = np.cross(u0, [0, 0, 1.0])
    a /= np.linalg.norm(a)
    # plano horizontal: lejos de la pantalla, del rayo y del borde
    rng = np.random.default_rng(0)
    s, w = rng.uniform(-3, 3, 4000), rng.uniform(-3, 3, 4000)
    P = s[:, None] * u0 + w[:, None] * a
    r = np.linalg.norm(P, axis=1)
    sel = (P[:, 1] > 0.9) & (r < D.R - 0.2) & (np.abs(w) > 0.2)
    P, r = P[sel], r[sel]
    px, py = _pix(rd, P, cam)
    leido = _invertir(img[np.round(py).astype(int), np.round(px).astype(int)], _lut(CMAP_P), (-CAMPO_LIM, CAMPO_LIM))
    fase = np.exp(2j * np.pi * t / CICLO_S)
    modelo = np.clip(np.real(D.fis.H(est.pos, P, est.f) @ est.U * fase) * r / D.R / c["pb"], -CAMPO_LIM, CAMPO_LIM)
    ok = np.isfinite(leido)
    assert ok.sum() > 300
    err = np.abs(leido[ok] - modelo[ok])
    assert np.median(err) < 0.06 and np.percentile(err, 90) < 0.25, (np.median(err), np.percentile(err, 90))
    # cúpula: puntos de la mitad lejana, por encima del plano y lejos de la diana y del borde
    d = rd._dir(cam["az"], cam["el"])
    U = direction(rng.uniform(-80, 80, 3000), rng.uniform(12, 80, 3000))
    sel = (U @ d < -0.25) & (np.degrees(np.arccos(np.clip(U @ u0, -1, 1))) > 8) & (U[:, 1] > 0.2)
    U = U[sel]
    px, py = _pix(rd, D.R * U, cam)
    leido = _invertir(img[np.round(py).astype(int), np.round(px).astype(int)], _lut(CMAP_DB), (DB_MIN, DB_MAX))
    p = D.fis.H(est.pos, D.R * U, est.f) @ est.U
    modelo = np.clip(20 * np.log10(np.abs(p) / c["pb"]), DB_MIN, DB_MAX)
    ok = np.isfinite(leido)
    assert ok.sum() > 200
    err = np.abs(leido[ok] - modelo[ok])
    assert np.median(err) < 0.6 and np.percentile(err, 90) < 2.0, (np.median(err), np.percentile(err, 90))


# --------------------------------------------------------------------------- render (requiere pyvista/VTK)
@pytest.fixture(scope="module")
def render(D):
    _requiere_render()
    from electroacoustic_simulator.animacion.matriz import render as rd
    return rd.Render(D, LANGS, res=720)


@pytest.mark.parametrize("cid,tc", [("gancho", 2.0), ("gancho", 5.4), ("problema", 4.5), ("piston", 5.0),
                                    ("superposicion", 6.0), ("limites", 9.5), ("reales", 3.7), ("reales", 8.5),
                                    ("robusto", 5.0), ("direccion", 21.0), ("resumen", 5.5)])
def test_lienzo_escribe_el_manifiesto(render, man, D, cid, tc):
    """El lienzo dibuja exactamente lo del manifiesto: rótulo, las últimas tres frases (la actual marcada), la cifra
    destacada vigente, la excursión y solo las tarjetas con contenido."""
    from electroacoustic_simulator.animacion.matriz import guion as gu
    t = gu.inicio(cid) + tc
    _, it, c = render.cuadro(t)
    for lang in LANGS:
        L = render.L[lang]
        dib = L.dibujados
        ct = _paso(man, lang, cid, it.paso)
        evs = _eventos(man, lang, cid)
        if cid in ("gancho", "resumen"):
            assert dib["que_pasa"] == [] and dib["hero"] is None and not any(dib["tarjetas"].values())
            if cid == "gancho":
                assert L.t_big.get_text() == (man[lang]["fijos"]["titulo"][0] if tc > 4.5 else "")
            continue
        assert dib["rotulo"][1:3] == [ct["titulo"], ct["sub"]]
        vig = [i for i, ev in enumerate(evs) if ev["t"] <= it.t_cap + 1e-9]
        assert dib["que_pasa"] == [(evs[i]["frase"], i == vig[-1]) for i in vig[-3:]]
        hero = None
        for i in vig:
            if evs[i]["hero"] != "=":
                hero = evs[i]["hero"]
        if cid == "direccion":
            k = c["est"].extra["k"]
            tr = man[lang]["trayectoria"][k]
            assert dib["hero"]["valor"] == tr["contraste"].split(": ")[1]
            assert dib["hero"]["lineas"][0] == tr["pedida"] and dib["rotulo"][3] == tr["tramo"]
        else:
            assert dib["hero"] == hero
        exc = any(evs[i]["excursion"] for i in vig)
        assert (dib["excursion"] is not None) == exc
        if exc:
            assert dib["excursion"] == man[lang]["excursion"][cid]
        assert dib["tarjetas"] == {"qep": True, "filtros": c is not None,
                                   "resultado": dib["hero"] is not None or exc}
        if cid == "reales" and it.paso == 1:
            assert dib["rotulo"][3].endswith(f"{gu.n_reales(D, it)}/64")
        if c is not None:
            f = dib["fasores"]
            assert f["trasera"] == gu.vista_trasera(t)
            assert np.allclose(f["x"], c["est"].pos[:, 0] if f["trasera"] else -c["est"].pos[:, 0])


def test_cupula_planos_y_conos_de_la_escena(render, D, pub):
    """Colores de la cúpula, geometría, colores y opacidad de los planos, diana, estela y conos de la escena 3D son
    los del modelo; en la apertura y el capítulo 7 el plano es translúcido."""
    from electroacoustic_simulator.animacion.matriz import guion as gu
    from electroacoustic_simulator.animacion.matriz import render as rd
    from electroacoustic_simulator.animacion.matriz.escena3d import (
        rgb_nivel,
        rgba_plano,
    )
    for cid, tc in (("superposicion", 8.5), ("direccion", 3.0), ("gancho", 4.0)):
        t = gu.inicio(cid) + tc
        _, it, c = render.cuadro(t)
        e3 = render.e3
        assert np.array_equal(np.asarray(e3.cupula["rgb"]), rgb_nivel(c["dbm"]).reshape(-1, 3)[e3._orden_cupula()])
        vis = rd.visibilidad(D, it, c)
        if cid != "superposicion":
            assert max(vis["planos"]) <= rd.ALFA_PLANO_TRAY + 1e-12 and max(vis["planos"]) > 0
        for k in (0, 1):
            assert e3.act_planos[k].GetVisibility() == bool(vis["planos"][k] > 0)
            if vis["planos"][k] > 0:
                P, Z, A = c["planos"][k]
                assert np.allclose(e3.planos[k].points, np.column_stack([P[..., j].ravel(order="F") for j in range(3)]))
                assert np.array_equal(np.asarray(e3.planos[k]["rgba"]),
                                      rgba_plano(Z, A, vis["planos"][k]).reshape(-1, 4, order="F"))
        assert np.allclose(np.asarray(e3.diana.points).mean(0), c["est"].u0 * D.R, atol=1e-3)
        assert np.allclose(e3.m64.conos["v"], c["vel"][e3.m64.ids])
        est_u = vis["estela"]
        assert e3.act_estela.GetVisibility() == (est_u is not None and len(est_u) > 1)
        if est_u is not None:
            assert np.allclose(np.asarray(e3.estela.points)[-1], est_u[-1] * D.R * 0.995)


def test_videos_publicados():
    from electroacoustic_simulator.animacion.matriz import guion as gu
    if shutil.which("ffprobe") is None:
        pytest.skip("falta ffprobe")
    for nombre in ("haz_matriz.mp4", "haz_matriz_en.mp4"):
        mp4 = OUT / nombre
        if not mp4.exists():
            pytest.skip(f"falta {nombre}")
        o = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json",
                                       str(mp4)], capture_output=True, text=True, check=True).stdout)
        v = [s for s in o["streams"] if s["codec_type"] == "video"]
        assert len(v) == 1 and not [s for s in o["streams"] if s["codec_type"] == "audio"]
        v = v[0]
        assert (v["codec_name"], v["pix_fmt"], v["width"], v["height"]) == ("h264", "yuv420p", 1920, 1080)
        assert v["r_frame_rate"] == "30/1"
        assert abs(float(o["format"]["duration"]) - gu.DURACION) < 0.05
        # procedencia en los metadatos: el commit de AcousticBeamforming del manifiesto
        pr = json.loads((OUT / "textos.json").read_text(encoding="utf-8"))["procedencia"]
        assert pr["acoustic_beamforming_commit"] in o["format"].get("tags", {}).get("comment", "")
