"""Animación v2 de la matriz 8 × 8 (electroacoustic_simulator.animacion.matriz): lo que se ve sale de lo publicado.

(a) Cifras en pantalla, en español y en inglés: los manifiestos ``results/animacion_matriz/textos{,_en}.json`` son
    los que escribe el código actual y cada cifra coincide con un cálculo independiente sobre
    ``results/matriz_capitulos/`` y ``results/matriz_8x8/`` de AcousticBeamforming y el banco; ambos idiomas dicen
    las mismas cifras; ninguna línea pasa de 15 palabras; el lienzo escribe exactamente esos textos.
(b) Campos: planos de presión instantánea, cúpula de nivel y conos coinciden con ``propagation.baffled_piston`` y las
    ganancias del banco en puntos de control; los planos y la cúpula se leen además de vuelta desde los píxeles del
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
from acoustic_beamforming.steering import bright_cap, direction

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
@pytest.mark.parametrize("lang", LANGS)
def test_manifiesto_es_el_del_codigo(man, D, lang):
    from electroacoustic_simulator.animacion.matriz.render import manifiesto
    assert man[lang] == json.loads(json.dumps(manifiesto(D, lang), ensure_ascii=False))


@pytest.mark.parametrize("lang", LANGS)
def test_cifras_de_los_capitulos(man, pub, lang):
    cap, cfg, cfg_cap = pub["cap"]["casos"], pub["cfg"], pub["cfg_cap"]
    tx = lambda cid, p=0: " ".join(sum((v if isinstance(v, list) else [v]  # noqa: E731
                                        for v in _paso(man, lang, cid, p).values()), []))

    def ac(m):
        a = m["contraste_dB"]
        return (f"{_n(a['p50'], 1, lang)} dB", f"{_n(a['p5'], 1, lang)} – {_n(a['p95'], 1, lang)} dB")
    # pistón
    m = cap["piston"]
    assert np.isclose(m["ka"], 2 * np.pi * m["f_Hz"] / pub["c"] * pub["bank"].radius, rtol=1e-6)
    assert f"ka = {_n(m['ka'], 2, lang)}" in tx("piston")
    assert f"{_n(m['nivel_rel_eje_dB']['90'], 2, lang)} dB" in tx("piston")
    # superposición, límites, reales, robusto: contraste mediano y p5–p95 de los 80 arreglos de evaluación
    for cid, p, caso in (("superposicion", 0, "en_fase"), ("superposicion", 1, "retardo_suma"),
                         ("limites", 0, "robusto_250"), ("limites", 1, "robusto_1000"), ("limites", 2, "robusto_3150"),
                         ("reales", 1, "sin_robustez"), ("robusto", 0, "robusto_1000")):
        a50, rng = ac(cap[caso])
        assert a50 in tx(cid, p) and rng in tx(cid, p), (cid, p)
    for cid, p, caso in (("superposicion", 0, "en_fase"), ("superposicion", 1, "retardo_suma"),
                         ("limites", 1, "robusto_1000")):
        assert f"{_n(cap[caso]['ancho_3dB_horizontal_deg'], 0, lang)}°" in tx(cid, p)
    assert cap["robusto_250"]["ancho_3dB_horizontal_deg"] is None  # «llega al borde del hemisferio»
    for p, caso in ((0, "robusto_250"), (1, "robusto_1000"), (2, "robusto_3150")):
        assert f"φ {_n(cap[caso]['pico']['phi'], 0, lang)}°" in tx("limites", p)
    assert f"{_n(cap['sin_robustez']['contraste_nominal_dB'], 1, lang)} dB" in tx("reales", 0)
    # rejilla: criterio y dirección predichos recalculados aquí
    d, th = cfg["matriz"]["separacion_m"], np.deg2rad(cfg_cap["direccion"]["phi"])
    fmax = pub["c"] / (d * (1 + abs(np.sin(th))))
    rj = cap["rejilla"]
    assert np.isclose(rj["f_max_sin_rejilla_Hz"], fmax)
    assert f"{_n(fmax / 1000, 2, lang)} kHz" in tx("limites", 1)
    f3 = cfg_cap["frecuencias_Hz"][2]
    phi_r = np.rad2deg(np.arcsin(np.sin(th) - pub["c"] / f3 / d))
    assert np.isclose(rj["phi_rejilla_deg"][f"{f3:g}"], phi_r)
    assert f"{_n(phi_r, 1, lang)}°" in tx("limites", 2)
    assert f"{_n(cap['robusto_3150']['nivel_en_rejilla_dB'], 1, lang)} dB" in tx("limites", 2)
    # dispersión de las unidades
    sbl = 100 * pub["bank"].metadata["sigma_rel"]["bl"]
    assert f"σ_Bl = {_n(sbl, 1, lang)} %" in tx("reales", 1)
    assert f"s = {_n(pub['rs']['ganancia_1kHz']['s'], 2, lang)}" in tx("reales", 1)
    # excursión p95 de cada paso
    for c in man[lang]["capitulos"]:
        for p, ex in enumerate(c["excursion"]):
            if ex is not None:
                assert ex[1] == cap[ex[0]]["excursion_p95_mm"]
    assert cap["sin_robustez"]["supera_xmax"] and not cap["robusto_1000"]["supera_xmax"]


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
            out += [t["titulo"], t["sub"], *t["teoria"], *t["resultado"]]
    for c in m["trayectoria"]:
        out += list(c.values())
    return [ln for s in out for ln in s.split("\n")]


@pytest.mark.parametrize("lang", LANGS)
def test_textos_breves(man, lang):
    """Cada línea tiene como máximo 15 palabras (sin contar símbolos sueltos como «·» o «×»)."""
    for ln in _lineas(man[lang]):
        assert sum(any(ch.isalnum() for ch in w) for w in ln.split()) <= 15, ln


def test_mismas_cifras_en_ambos_idiomas(man):
    num = re.compile(r"−?\d+(?:[.,]\d+)?")
    for es, en in zip(_lineas(man["es"]), _lineas(man["en"])):
        assert [x.replace(",", ".") for x in num.findall(es)] == num.findall(en), (es, en)


# --------------------------------------------------------------------------- (b) campos frente al modelo
def _estado_indep(pub, cid, paso, k=None):
    """U, f, posiciones y u0 de un paso, desde lo publicado (sin el módulo de la animación)."""
    cap, cfg_cap, r = pub["cap"]["casos"], pub["cfg_cap"], pub["r"]
    pos = r["posiciones"]
    if cid == "direccion":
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
    U = q if (cid == "reales" and paso == 0) else q * pub["g"](f)
    return pos, f, U, u0


CONTROL = [("piston", 0, 7.0), ("superposicion", 0, 4.0), ("superposicion", 1, 12.0), ("limites", 2, 15.0),
           ("reales", 0, 3.0), ("reales", 1, 11.0), ("robusto", 0, 6.0), ("direccion", 0, 4.37),
           ("direccion", 0, 21.0)]


@pytest.mark.parametrize("cid,paso,tc", CONTROL)
def test_campos_iguales_al_modelo(D, pub, cid, paso, tc):
    from electroacoustic_simulator.animacion.matriz import guion as gu
    from electroacoustic_simulator.animacion.matriz.datos import CICLO_S, R_MIN
    t = gu.inicio(cid) + tc
    it = gu.instante(t)
    assert (it.cap.cid, it.paso) == (cid, paso)
    est = gu.estado(D, it)
    k = est.extra.get("k")
    if cid == "direccion":
        assert k == int(round(tc * D.fps))
    pos, f, U, u0 = _estado_indep(pub, cid, paso, k)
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
        P, Z = c["planos"][kk]
        idx = np.argwhere(np.isfinite(Z))
        assert len(idx) > 1000
        n = np.cross(u0, ejes[kk])
        assert np.allclose(P[np.isfinite(Z)] @ n, 0, atol=1e-12)  # puntos en el plano {u0, eje}
        for ii, jj in idx[rng.choice(len(idx), 25, replace=False)]:
            x = P[ii, jj]
            rr = np.linalg.norm(x)
            assert x[1] >= 0 and R_MIN <= rr <= R + 1e-9
            assert np.isclose(Z[ii, jj], np.real((H(pos, x[None], f) @ U)[0] * fase) * rr / R / pb, atol=1e-9)
    # conos: velocidad instantánea relativa al máximo de referencia
    assert np.allclose(c["vel"], np.real(U * fase) / est.umax)


def test_signo_de_phi_en_la_escena_y_en_los_fasores(D):
    """φ > 0 es −x; desde detrás de la matriz se dibuja a la izquierda en la escena 3D y en el panel de fasores."""
    from electroacoustic_simulator.animacion.matriz import guion as gu
    from electroacoustic_simulator.animacion.matriz import render as rd
    for cid, tc in (("superposicion", 12.0), ("direccion", 4.37)):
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
    from PIL import Image

    from electroacoustic_simulator.animacion.matriz import guion as gu
    from electroacoustic_simulator.animacion.matriz import render as rd
    from electroacoustic_simulator.animacion.matriz.escena3d import CMAP_DB, CMAP_P
    from electroacoustic_simulator.animacion.matriz.datos import CICLO_S, DB_MAX, DB_MIN, CAMPO_LIM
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
    pytest.importorskip("pyvista")
    from electroacoustic_simulator.animacion.matriz import render as rd
    return rd.Render(D, LANGS, res=720)


@pytest.mark.parametrize("cid,tc", [("problema", 9.0), ("superposicion", 12.0), ("limites", 15.0),
                                    ("direccion", 21.0)])
def test_lienzo_escribe_el_manifiesto(render, man, D, cid, tc):
    from electroacoustic_simulator.animacion.matriz import guion as gu
    t = gu.inicio(cid) + tc
    _, it, c = render.cuadro(t)
    for lang in LANGS:
        L = render.L[lang]
        ct = _paso(man, lang, cid, it.paso)
        dib = L.dibujados
        assert dib["ecuacion"] == ct["ecuacion"]
        assert [x for x in dib["teoria"] if x] == ct["teoria"]
        assert dib["rotulo"][1:3] == [ct["titulo"], ct["sub"]]
        if cid == "direccion":
            tr = man[lang]["trayectoria"][c["est"].extra["k"]]
            assert [x for x in dib["resultado"] if x] == [tr[k] for k in ("contraste", "rango", "pedida", "maximo", "dif")]
            assert dib["rotulo"][3] == tr["tramo"]
        else:
            assert [x for x in dib["resultado"] if x] == ct["resultado"]
        if c is not None and cid != "problema":
            f = dib["fasores"]
            assert f["trasera"] == gu.vista_trasera(t)
            assert np.allclose(f["x"], c["est"].pos[:, 0] if f["trasera"] else -c["est"].pos[:, 0])


def test_cupula_planos_y_conos_de_la_escena(render, D):
    """Colores de la cúpula, geometría y colores de los planos, diana y conos de la escena 3D son los del modelo."""
    from electroacoustic_simulator.animacion.matriz import guion as gu
    from electroacoustic_simulator.animacion.matriz import render as rd
    from electroacoustic_simulator.animacion.matriz.escena3d import rgb_nivel, rgba_presion
    t = gu.inicio("superposicion") + 12.0
    _, it, c = render.cuadro(t)
    e3 = render.e3
    assert np.array_equal(np.asarray(e3.cupula["rgb"]), rgb_nivel(c["dbm"]).reshape(-1, 3)[e3._orden_cupula()])
    vis = rd.visibilidad(D, it, c)
    for k in (0, 1):
        assert e3.act_planos[k].GetVisibility() == bool(vis["planos"][k] > 0)
        if vis["planos"][k] > 0:
            P, Z = c["planos"][k]
            assert np.allclose(e3.planos[k].points, np.column_stack([P[..., j].ravel(order="F") for j in range(3)]))
            assert np.array_equal(np.asarray(e3.planos[k]["rgba"]), rgba_presion(Z).reshape(-1, 4, order="F"))
    assert np.allclose(np.asarray(e3.diana.points).mean(0), c["est"].u0 * D.R, atol=1e-3)
    assert np.allclose(e3.m64.conos["v"], c["vel"][e3.m64.ids])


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
