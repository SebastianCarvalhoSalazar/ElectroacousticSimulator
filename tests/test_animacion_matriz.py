"""Animación de la matriz 8 × 8 (electroacoustic_simulator.animacion.matriz): lo que se ve sale de lo publicado.

(a) Cifras en pantalla: cada texto del manifiesto ``results/animacion_matriz/textos.json`` coincide con
    ``results/matriz_8x8/{direcciones.npz, resumen.json}``, ``examples/matriz_8x8.json`` y el banco de
    AcousticBeamforming; los artistas del lienzo escriben exactamente esos textos.
(b) Campos: el globo, el mapa, la planta, el corte vertical y los conos coinciden con un cálculo independiente con
    ``propagation.baffled_piston`` y las ganancias del banco en puntos de control; el mapa y la planta se leen además
    de vuelta desde los píxeles del fotograma publicado (inversión de la tabla de colores). Se comprueba el signo de
    φ en todas las vistas y que matriz, globo y diana caben en la zona segura fuera del plano cercano.
"""

from __future__ import annotations

import json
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
CFG = ABF / "examples" / "matriz_8x8.json"
OUT = ROOT / "results" / "animacion_matriz"
K_CONTROL = [0, 131, 400, 590, 700, 905, 1079]

pytestmark = pytest.mark.skipif(not (RES / "direcciones.npz").exists(),
                                reason="faltan los resultados publicados de la matriz en AcousticBeamforming")


def _es(x, nd=1):
    x = round(float(x), nd) + 0.0
    return f"{x:.{nd}f}".replace(".", ",").replace("-", "−")


@pytest.fixture(scope="module")
def pub():
    """Resultados publicados y banco, leídos sin pasar por el módulo de la animación."""
    cfg = json.loads(CFG.read_text(encoding="utf-8"))
    r = dict(np.load(RES / "direcciones.npz"))
    rs = json.loads((RES / "resumen.json").read_text(encoding="utf-8"))
    bank = load_source_bank((CFG.parent / cfg["banco"]).resolve())
    i_f = bank.freq_index(cfg["f_Hz"])
    g = bank.gains[cfg["arreglo_dibujado"], :, i_f]
    air = bank.metadata["air"]

    def H(rec):
        return baffled_piston(r["posiciones"], rec, cfg["f_Hz"], bank.radius, c=air["c"], rho=air["rho"])
    return dict(cfg=cfg, r=r, rs=rs, bank=bank, g=g, H=H)


@pytest.fixture(scope="module")
def D():
    from electroacoustic_simulator.animacion.matriz.datos import Datos
    return Datos()


@pytest.fixture(scope="module")
def man():
    p = OUT / "textos.json"
    if not p.exists():
        pytest.skip("falta textos.json (python -m electroacoustic_simulator.animacion.matriz.render --storyboard)")
    return json.loads(p.read_text(encoding="utf-8"))


# --------------------------------------------------------------------------- (a) cifras en pantalla
def test_textos_fijos_salen_de_lo_publicado(man, pub, D):
    from electroacoustic_simulator.animacion.matriz.render import textos_fijos
    F = man["fijos"]
    assert F == textos_fijos(D)  # el manifiesto es el que escribe el código actual
    cfg, rs, bank = pub["cfg"], pub["rs"], pub["bank"]
    m = cfg["matriz"]
    todo = " ".join(s for v in F.values() for s in v)
    assert f"Matriz {m['nx']} × {m['nz']}" in F["cabecera"][1]
    assert f"{m['separacion_m'] * 1000:g} mm" in F["cabecera"][1] and f"{cfg['f_Hz'] / 1000:g} kHz" in todo
    assert F["titulo"][1].startswith(f"{m['nx'] * m['nz']} altavoces")
    assert f"σ_Bl = {_es(100 * bank.metadata['sigma_rel']['bl'])} %" in todo
    n_ev = cfg["arreglos_evaluacion"][1] - cfg["arreglos_evaluacion"][0]
    assert f"{n_ev} arreglos de evaluación, {cfg['evaluacion']['n_puntos_hemisferio']} direcciones" in todo
    assert f"a {cfg['distancia_m']:g} m" in todo
    # cierre: cifras de resumen.json, que a su vez resumen direcciones.npz
    r = pub["r"]
    p50 = np.median(r["contraste"], axis=1)
    assert np.isclose(rs["contraste_p50_dB"]["min"], p50.min()) and np.isclose(rs["contraste_p50_dB"]["max"], p50.max())
    assert np.isclose(rs["dif_deg"]["max"], r["dif_deg"].max())
    assert np.isclose(rs["dif_deg"]["mediana"], np.median(r["dif_deg"]))
    c = F["cierre"][1]
    assert f"{_es(p50.min())} a {_es(p50.max())} dB" in c
    assert f"a {_es(np.median(r['dif_deg']))}° de la pedida (mediana); {_es(r['dif_deg'].max())}° como máximo" in c
    assert "Simulación, no medición" in c and "régimen estacionario" in todo


def test_textos_breves(man):
    """Cada línea de texto tiene como máximo 15 palabras (sin contar símbolos sueltos como «·» o «×»)."""
    for v in man["fijos"].values():
        for s in v:
            for linea in s.split("\n"):
                n = sum(any(ch.isalnum() for ch in w) for w in linea.split())
                assert n <= 15, linea


def test_cifras_de_cada_cuadro(man, pub):
    """Todos los cuadros del video: dirección pedida, máximo, diferencia y contraste publicados, sin interpolar."""
    r, cfg = pub["r"], pub["cfg"]
    fps, n = cfg["fps"], len(r["t"])
    k_dib = cfg["arreglo_dibujado"] - cfg["arreglos_evaluacion"][0]
    v = man["video"]
    assert len(man["cuadros"]) == round(v["duracion_s"] * fps) and v["duracion_s"] == v["titulo_s"] + n / fps + v["cierre_s"]
    usados = set()
    for c in man["cuadros"]:
        t = c["t"]
        k = 0 if t < v["titulo_s"] else min(n - 1, round((t - v["titulo_s"]) * fps))
        assert c["k"] == k
        if v["titulo_s"] <= t < v["titulo_s"] + n / fps:
            usados.add(k)
        ac = r["contraste"][k]
        assert c["pedida"] == f"φ {_es(r['phi'][k])}°  e {_es(r['e'][k])}°"
        assert c["maximo"] == f"φ {_es(r['pico_phi'][k], 0)}°  e {_es(r['pico_e'][k], 0)}°"
        assert c["dif"] == f"a {_es(r['dif_deg'][k])}° de la pedida"
        assert c["contraste"] == f"{_es(np.median(ac))} dB"
        assert c["contraste_2"] == (f"p5–p95: {_es(np.percentile(ac, 5))}–{_es(np.percentile(ac, 95))} dB\n"
                                    f"arreglo dibujado: {_es(ac[k_dib])} dB")
        seg = cfg["trayectoria"][int(r["segmento"][k])]
        if v["titulo_s"] <= t < v["titulo_s"] + n / fps:
            assert c["rotulo"][1] == seg["nombre"]
        else:
            assert c["rotulo"] == ["", "", ""]
    assert usados == set(range(n))  # cada cuadro publicado aparece exactamente en su instante


# --------------------------------------------------------------------------- (b) campos frente al modelo
def _U(pub, k):
    return pub["g"] * pub["r"]["q"][k]


@pytest.mark.parametrize("k", K_CONTROL)
def test_campos_iguales_al_modelo(D, pub, k):
    from electroacoustic_simulator.animacion.matriz import datos as dt
    r, cfg, H = pub["r"], pub["cfg"], pub["H"]
    R = cfg["distancia_m"]
    t = dt.O_INI + k / cfg["fps"] + 0.013  # instante dentro del cuadro k
    c = D.campo(t)
    assert c["k"] == k
    U = _U(pub, k)
    assert np.allclose(c["U"], U, rtol=1e-14, atol=0)  # filtros publicados del cuadro, sin interpolar
    u0 = direction(r["phi"][k], r["e"][k])
    # nivel de la zona brillante (normalización de globo, mapa y cortes)
    b = cfg["brillante"]
    pb = np.sqrt(np.mean(np.abs(H(R * bright_cap(u0, b["radio_anillo_deg"], b["n_anillo"])) @ U) ** 2))
    assert np.isclose(c["pb"], pb, rtol=1e-9)
    # mapa y globo en direcciones de control
    rng = np.random.default_rng(k)
    for phi, e in zip(rng.uniform(-89, 89, 12), rng.uniform(-89, 89, 12)):
        i, j = int(round(e + 90)), int(round(phi + 90))
        u = direction(D.map_phi[j], D.map_e[i])
        p = (H(R * u[None]) @ U)[0]
        assert np.isclose(c["dbm"][i, j], 20 * np.log10(abs(p) / pb), atol=1e-9)
        rad = dt.R_GLOBO * min(abs(p) / pb, dt.PMAX) / dt.PMAX
        assert np.allclose(D.globo(c)[i, j], rad * u, atol=1e-12)
    # máximo del mapa = máximo publicado
    i, j = np.unravel_index(np.argmax(np.abs(c["pmap"])), c["pmap"].shape)
    assert (D.map_phi[j], D.map_e[i]) == (r["pico_phi"][k], r["pico_e"][k])
    # planta y corte vertical: Re{p e^{jωt}}·r/R/pb en puntos de control (φ > 0 a la derecha = −x)
    fase = np.exp(2j * np.pi * t / dt.CICLO_S)
    for il, jl in ((20, 60), (75, 150), (140, 250), (100, 30)):
        xl, yd = D.xl[jl], D.yd[il]
        rr = np.hypot(xl, yd)
        val = c["camp_h"][il, jl]
        if yd < dt.R_MIN or rr > R:
            assert np.isnan(val)
            continue
        p = (H(np.array([[-xl, yd, 0.0]])) @ U)[0]
        assert np.isclose(val, np.real(p * fase) * rr / R / pb, atol=1e-9)
    ph = np.deg2rad(r["phi"][k])
    for iz, js in ((100, 60), (40, 120), (170, 100)):
        s, z = D.vs[js], D.vz[iz]
        pt = np.array([[-s * np.sin(ph), s * np.cos(ph), z]])
        rr = np.linalg.norm(pt)
        val = c["camp_v"][iz, js]
        if s < dt.R_MIN or rr > R:
            assert np.isnan(val)
            continue
        assert np.isclose(val, np.real((H(pt) @ U)[0] * fase) * rr / R / pb, atol=1e-9)
    # conos: velocidad instantánea relativa al máximo de toda la trayectoria
    umax = np.abs(pub["g"] * r["q"]).max()
    assert np.allclose(c["vel"], np.real(U * fase) / umax)


def _lut(cmap):
    return np.asarray(cmap(np.linspace(0, 1, 256)))[:, :3]


def _invertir(rgb, lut, lim, tol=0.035):
    """Píxeles → valor por la entrada más cercana de la tabla; NaN si ningún color de la tabla está cerca."""
    d = np.linalg.norm(rgb[:, None, :] - lut[None], axis=-1)
    j = d.argmin(1)
    v = lim[0] + (lim[1] - lim[0]) * j / 255
    return np.where(d.min(1) < tol, v, np.nan)


def _bilineal(Z, fi, fj):
    i0 = np.clip(np.floor(fi).astype(int), 0, Z.shape[0] - 2)
    j0 = np.clip(np.floor(fj).astype(int), 0, Z.shape[1] - 2)
    a, b = np.clip(fi - i0, 0, 1), np.clip(fj - j0, 0, 1)
    return ((1 - a) * (1 - b) * Z[i0, j0] + a * (1 - b) * Z[i0 + 1, j0] + (1 - a) * b * Z[i0, j0 + 1]
            + a * b * Z[i0 + 1, j0 + 1])


def _fotograma(t):
    from electroacoustic_simulator.animacion.matriz.render import nombre_fotograma
    p = OUT / "fotogramas" / f"{nombre_fotograma(t)}.png"
    if not p.exists():
        pytest.skip(f"falta {p.relative_to(ROOT)}")
    from PIL import Image
    return np.asarray(Image.open(p).convert("RGB")) / 255.0


@pytest.mark.parametrize("t_foto", [8.37, 22.43])
def test_pixeles_del_mapa_y_la_planta(D, t_foto):
    """El mapa y la planta del fotograma publicado, leídos píxel a píxel, coinciden con el modelo."""
    from electroacoustic_simulator.animacion.matriz import render as rd
    img = _fotograma(round(t_foto * D.fps) / D.fps)
    t = round(t_foto * D.fps) / D.fps
    c = D.campo(t)
    # mapa: lejos de las líneas dibujadas encima (trayectoria, anillo, marcas)
    x0, y0, w, h = rd.MAPA
    tray = D.trayectoria
    P, E = np.meshgrid(np.arange(-84, 85, 3.0), np.arange(-84, 85, 3.0))
    lejos = np.min(np.hypot(P.ravel()[:, None] - tray[None, :, 0], E.ravel()[:, None] - tray[None, :, 1]), 1) > 5
    lejos &= np.hypot(P.ravel() - c["phi"], E.ravel() - c["e"]) > 10
    lejos &= np.hypot(P.ravel() - c["pico"][0], E.ravel() - c["pico"][1]) > 10
    phi, e = P.ravel()[lejos], E.ravel()[lejos]
    xs = np.round(x0 + (phi + 90) / 180 * w).astype(int)
    ys = np.round(y0 + (90 - e) / 180 * h).astype(int)
    leido = _invertir(img[ys, xs], _lut(rd.CMAP_DB), (rd.DB_MIN, rd.DB_MAX))
    # coordenadas exactas del centro del píxel en índices de la rejilla (imshow: celdas de 180/181°)
    n = len(D.map_phi)
    fj = ((xs + 0.5 - x0) / w * 180) / (180 / n) - 0.5
    fi = ((h - (ys + 0.5 - y0)) / h * 180) / (180 / n) - 0.5
    modelo = np.clip(_bilineal(c["dbm"], fi, fj), rd.DB_MIN, rd.DB_MAX)
    ok = np.isfinite(leido)
    assert ok.sum() > 200
    err = np.abs(leido[ok] - modelo[ok])
    assert np.median(err) < 0.4 and np.percentile(err, 95) < 1.5, (np.median(err), np.percentile(err, 95))
    # planta: lejos de la matriz, del arco, de la línea de dirección y del rótulo «φ + →»
    x0, y0, w, h = rd.PLANTA
    R = D.R
    XL, YD = np.meshgrid(np.linspace(-2.8, 2.8, 57), np.linspace(0.3, 2.8, 26))
    xl, yd = XL.ravel(), YD.ravel()
    ph = np.deg2rad(c["phi"])
    dlin = np.abs(xl * np.cos(ph) - yd * np.sin(ph))  # distancia a la recta de la dirección pedida
    sel = (np.hypot(xl, yd) < R - 0.15) & (dlin > 0.15) & ~((xl > 1.5) & (yd > 2.4))
    xl, yd = xl[sel], yd[sel]
    xs = np.round(x0 + (xl + R) / (2 * R) * w).astype(int)
    ys = np.round(y0 + yd / R * h).astype(int)
    leido = _invertir(img[ys, xs], _lut(rd.CMAP_P), (-rd.CAMPO_LIM, rd.CAMPO_LIM))
    nx, ny = len(D.xl), len(D.yd)
    fj = ((xs + 0.5 - x0) / w * 2 * R) / (2 * R / nx) - 0.5
    fi = ((ys + 0.5 - y0) / h * R) / (R / ny) - 0.5
    modelo = np.clip(_bilineal(np.nan_to_num(c["camp_h"]), fi, fj), -rd.CAMPO_LIM, rd.CAMPO_LIM)
    ok = np.isfinite(leido)
    assert ok.sum() > 300
    err = np.abs(leido[ok] - modelo[ok])
    assert np.median(err) < 0.06 and np.percentile(err, 95) < 0.3, (np.median(err), np.percentile(err, 95))


def test_signo_de_phi_en_todas_las_vistas(D):
    """φ > 0 se dibuja a la derecha en el mapa, la planta, el inserto y la escena 3D (todas vistas desde el frente)."""
    from electroacoustic_simulator.animacion.matriz import render as rd
    k = int(np.argmax(D.r["phi"]))  # máximo del barrido horizontal (φ > 0)
    t = rd.O_INI + k / D.fps
    c = D.campo(t, completo=False)
    assert c["phi"] > 40 and c["u0"][0] < 0  # convención de steering: φ > 0 ↔ −x
    # mapa: el máximo está en la mitad derecha (φ > 0 crece hacia la derecha en imshow con extent [−90, 90])
    assert c["pico"][0] > 0
    # planta: el eje lateral se dibuja con + a la derecha y corresponde a −x del modelo
    assert D.xl[-1] > 0 and np.allclose(D.H_h[-1], D.H(np.array([[-D.xl[-1], D.yd[-1], 0.0]]))[0])
    # escena 3D: la diana se proyecta a la derecha de la matriz con la cámara de ese instante
    plan = rd.plan_camara(D, [t])
    cam = plan[0]
    p = rd.proyectar(np.array([[0, 0, 0.0], c["u0"] * rd.R_DIANA]), cam["cam"], cam["foco"], rd.VA, rd.aspecto())
    assert p[1, 0] > p[0, 0]
    # inserto: cámara en +y mirando a −y con z arriba → derecha de la pantalla = −x (= φ > 0)
    f = np.array([0, 0, 0.0]) - np.array([0, 3, 0.0])
    assert np.allclose(np.cross(f / 3, [0, 0, 1]), [-1, 0, 0])


def test_encuadre_en_zona_segura(D):
    """Fuera del plano cercano, matriz, globo y diana caben en la zona segura en todos los cuadros."""
    from electroacoustic_simulator.animacion.matriz import render as rd
    ts = rd.tiempos(D)
    plan = rd.plan_camara(D, ts)
    lo, hi, b, tp = rd.ndc_caja(rd.SAFE)
    margen = 0.0
    revisados = 0
    for t, cam in zip(ts, plan):
        if cam["cercano"] > 0:
            continue
        c = D.campo(t, completo=False)
        p = rd.proyectar(rd.puntos_encuadre(D, c), cam["cam"], cam["foco"], rd.VA, rd.aspecto())
        assert p[:, 0].min() > lo - margen and p[:, 0].max() < hi + margen, t
        assert p[:, 1].min() > b - margen and p[:, 1].max() < tp + margen, t
        revisados += 1
    assert revisados > 0.9 * len(ts)


# --------------------------------------------------------------------------- render (requiere pyvista/VTK)
@pytest.fixture(scope="module")
def lienzo(D):
    pytest.importorskip("pyvista")
    from electroacoustic_simulator.animacion.matriz import render as rd
    ts = rd.tiempos(D)
    return rd.Lienzo(D, rd.plan_camara(D, ts), res=360), ts


@pytest.mark.parametrize("t", [2.0, 8.37, 33.2, 42.5])
def test_lienzo_escribe_el_manifiesto(lienzo, man, D, t):
    L, ts = lienzo
    i = int(round(t * D.fps))
    L.dibujar(i, ts[i])
    esperado = {k: v for k, v in man["cuadros"][i].items() if k not in ("t", "k")}
    assert L.textos_dibujados() == esperado


def test_globo_y_conos_de_la_escena(lienzo, D):
    """La malla del globo, sus colores, la diana y los conos de la escena 3D son los del modelo."""
    from electroacoustic_simulator.animacion.matriz import datos as dt
    from electroacoustic_simulator.animacion.matriz import render as rd
    L, ts = lienzo
    i = int(round(8.37 * D.fps))
    c = D.campo(ts[i])
    L.e3.actualizar(c, L.plan[i])
    G = D.globo(c)
    pts = np.asarray(L.e3.globo.points)
    assert np.allclose(pts, np.stack([G[..., k].ravel(order="F") for k in range(3)], 1))
    r = np.linalg.norm(pts, axis=1)
    ref = dt.R_GLOBO * np.minimum(np.abs(c["pmap"]) / c["pb"], dt.PMAX).ravel(order="F") / dt.PMAX
    assert np.allclose(r, ref, atol=1e-12) and r.max() <= dt.R_GLOBO + 1e-12
    assert np.allclose(L.e3.globo["db"], np.clip(c["dbm"], dt.DB_MIN, dt.DB_MAX).ravel(order="F"))
    assert np.allclose(np.asarray(L.e3.diana.points).mean(0), c["u0"] * rd.R_DIANA, atol=1e-3)
    assert np.allclose(L.e3.mz.conos["v"], c["vel"][L.e3.mz.ids])


def test_video_publicado():
    mp4 = OUT / "haz_matriz.mp4"
    if not mp4.exists() or shutil.which("ffprobe") is None:
        pytest.skip("falta el video o ffprobe")
    o = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(mp4)],
                                  capture_output=True, text=True, check=True).stdout)
    v = [s for s in o["streams"] if s["codec_type"] == "video"]
    assert len(v) == 1 and not [s for s in o["streams"] if s["codec_type"] == "audio"]
    v = v[0]
    assert (v["codec_name"], v["pix_fmt"], v["width"], v["height"]) == ("h264", "yuv420p", 1920, 1080)
    assert v["r_frame_rate"] == "30/1"
    assert abs(float(o["format"]["duration"]) - 44.0) < 0.05
