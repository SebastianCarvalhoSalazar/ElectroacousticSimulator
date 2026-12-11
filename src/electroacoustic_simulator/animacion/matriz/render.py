"""Animación 3D del haz de la matriz 8 × 8 de Dayton PC68-4 que se dirige a voluntad (1 kHz).

Todo lo que se ve sale de lo publicado en AcousticBeamforming (``datos.py``): filtros q por cuadro, contraste de
los 80 arreglos de evaluación, máximo simulado y nivel de la zona brillante; el campo se calcula con
``propagation.baffled_piston`` y las ganancias del arreglo dibujado. Ver ``docs/animacion_matriz.md``.

Uso (desde la raíz del repositorio)::

    python -m electroacoustic_simulator.animacion.matriz.render            # MP4 1080p30 + fotogramas + textos
    python -m electroacoustic_simulator.animacion.matriz.render --storyboard   # solo storyboard.md y textos.json
    python -m electroacoustic_simulator.animacion.matriz.render --instantes 8.37,31.5   # cuadros sueltos

Salida: results/animacion_matriz/{haz_matriz.mp4, fotogramas/*.png, storyboard.md, textos.json}

Convención de ángulos en TODAS las vistas (vistas desde el frente, lado del oyente):
φ > 0 hacia la derecha del oyente (= −x del modelo), e > 0 hacia arriba.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

os.environ.setdefault("PYVISTA_OFF_SCREEN", "true")
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import colorcet as cc  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pyvista as pv  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.colors import ListedColormap, to_rgb  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402
from PIL import Image  # noqa: E402
from scipy.ndimage import gaussian_filter1d, maximum_filter1d  # noqa: E402

from ..pro.escena import MARCO_LADO, Altavoz  # noqa: E402
from . import datos as dt  # noqa: E402
from .datos import CAMPO_LIM, DB_MAX, DB_MIN, O_FIN, O_INI, R_GLOBO, Datos  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "results" / "animacion_matriz"

for _f in font_manager.findSystemFonts():
    if "Inter" in Path(_f).name and "Display" not in Path(_f).name:
        font_manager.fontManager.addfont(_f)
plt.rcParams.update({"font.family": "Inter", "axes.unicode_minus": True})

# ----------------------------------------------------------------------------------------------- constantes de diseño
T = dict(fondo="#f4f4f2", pantalla="#e4e4e1", tinta="#1d2024", tinta2="#555b63", tinta3="#8a9099",
         linea="#d9dbde", acento="#c77d00", tarjeta="#ffffff", gris="#cfd1d4")
CMAP_P = ListedColormap(cc.cm["CET_D9"](range(256)), name="CET_D9")  # presión y velocidad (divergente)
CMAP_DB = ListedColormap(cc.cm["CET_L17"](range(256))[::-1], name="CET_L17_r")  # nivel (secuencial)
R_DIANA = R_GLOBO + 0.12
VA = 26.0  # ángulo de visión vertical de la cámara (°)
VIEW = (40, 150, 1170, 940)  # caja de la escena 3D (px de la maqueta 1920 × 1080)
SAFE = (330, 262, 1140, 912)  # zona segura: matriz, globo y diana caben aquí en todos los cuadros (salvo el cercano)
CERCANO_INI, CERCANO_DUR = 3.0, 2.4  # plano cercano: s desde el inicio del tramo «circulo», duración
FOTOGRAMAS = [2.0, 8.37, 15.0, 22.43, 31.5, 33.2, 42.5]  # instantes (s) de los PNG clave
MAPA = (1262, 226, 300, 300)  # x, y, ancho, alto (px de la maqueta)
PLANTA = (1262, 720, 390, 195)
VERTICAL = (1700, 720, 146, 195)


def ease(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def es(x, nd=1):
    """Número con coma decimal y signo menos tipográfico (sin «−0,0»)."""
    x = round(float(x), nd) + 0.0
    return f"{x:.{nd}f}".replace("-", "−").replace(".", ",")


def _gk(x):
    return f"{x:g}".replace(".", ",")


def ang_l(u):
    return np.rad2deg(np.arctan2(-u[..., 0], u[..., 1])), np.rad2deg(np.arcsin(np.clip(u[..., 2], -1, 1)))


def cercano(D: Datos):
    """(t0, t1) del plano cercano en tiempo de video, dentro del tramo «circulo» (o None)."""
    for s in D.tramos:
        if s.seg["tipo"] == "circulo":
            t0 = O_INI + s.t0 + CERCANO_INI
            return t0, t0 + CERCANO_DUR
    return None


# ----------------------------------------------------------------------------------------------- textos
def textos_fijos(D: Datos) -> dict:
    """Todos los textos fijos del video, escritos a partir de la configuración, el banco y el resumen publicados."""
    cfg, rs = D.cfg, D.resumen
    m = cfg["matriz"]
    n = m["nx"] * m["nz"]
    sep_mm = m["separacion_m"] * 1000
    f_txt = f"{_gk(D.f / 1000)} kHz" if D.f >= 1000 else f"{_gk(D.f)} Hz"
    ev = cfg["evaluacion"]
    sbl = es(100 * D.sigma_rel["bl"])
    p50, dd = rs["contraste_p50_dB"], rs["dif_deg"]
    return {
        "cabecera": ["Un haz de sonido que se dirige a voluntad",
                     f"Matriz {m['nx']} × {m['nz']} de Dayton PC68-4  ·  {_gk(sep_mm)} mm  ·  {f_txt}  ·  "
                     "filtros robustos por dirección"],
        "titulo": ["Un haz que apunta\na cualquier dirección",
                   f"{n} altavoces, un filtro por altavoz.\nLos filtros se recalculan para cada dirección pedida."],
        "leyenda": [f"Globo: color = nivel a {_gk(D.R)} m; radio proporcional a |p|",
                    "Conos: velocidad instantánea",
                    "Esfera naranja: dirección pedida.",
                    "Cada cuadro: régimen estacionario de esa dirección.",
                    f"Cámara lenta: un ciclo de {f_txt} dura {_gk(dt.CICLO_S)} s."],
        "tarjetas": ["Hacia dónde apunta",
                     f"Nivel a {_gk(D.R)} m en el hemisferio frontal, visto desde el frente",
                     "Línea blanca: recorrido completo de la dirección pedida.",
                     "Pedida  ( + )", "Máximo simulado  ( ○ )", "Contraste, mediana", f"de {D.n_eval} arreglos",
                     "Presión instantánea",
                     f"× r/{_gk(D.R)} m, relativa a la zona brillante. Gris: sin dato "
                     f"(< {_gk(100 * dt.R_MIN)} cm o fuera).",
                     "planta, vista desde arriba", "corte vertical del haz", "Matriz vista de frente"],
        "pie": ["Simulación, no medición.",
                "Pistones en pantalla infinita, campo lejano de cada pistón, sin acoplamiento.",
                f"Variabilidad Thiele–Small: σ_Bl = {sbl} %. Puntos de control a {_gk(D.R)} m.",
                f"Contraste: {D.n_eval} arreglos de evaluación, {ev['n_puntos_hemisferio']} direcciones. "
                "Se dibuja uno."],
        "cierre": ["Resumen del recorrido",
                   f"Contraste, mediana de {D.n_eval} arreglos: {es(p50['min'])} a {es(p50['max'])} dB.\n"
                   f"Máximo simulado a {es(dd['mediana'])}° de la pedida (mediana); {es(dd['max'])}° como máximo.\n"
                   "Simulación, no medición: pantalla infinita, sin acoplamiento mutuo."],
    }


def textos_cuadro(D: Datos, t: float) -> dict:
    """Textos que cambian con el cuadro (solo valores publicados en ``direcciones.npz``)."""
    k = D.cuadro(t)
    r = D.r
    ac = r["contraste"][k]
    s = D.tramo(t)
    rot = ("", "", "") if s in (None, "fin") else (s.numero, s.titulo, s.descripcion)
    return {"k": int(k),
            "pedida": f"φ {es(r['phi'][k])}°  e {es(r['e'][k])}°",
            "maximo": f"φ {es(r['pico_phi'][k], 0)}°  e {es(r['pico_e'][k], 0)}°",
            "dif": f"a {es(r['dif_deg'][k])}° de la pedida",
            "contraste": f"{es(np.median(ac))} dB",
            "contraste_2": f"p5–p95: {es(np.percentile(ac, 5))}–{es(np.percentile(ac, 95))} dB\n"
                           f"arreglo dibujado: {es(ac[D.k_dib])} dB",
            "rotulo": list(rot)}


# ----------------------------------------------------------------------------------------------- cámara
def _dir(az, el):
    a, e = np.deg2rad(az), np.deg2rad(el)
    return np.array([np.sin(a) * np.cos(e), np.cos(a) * np.cos(e), np.sin(e)])


def _nrm(v):
    return v / np.linalg.norm(v)


D_GENERAL = _dir(38, 20)
D_CERCANO = _dir(22, 10)


def _normal_diagonal(seg, signo):
    """Cámara perpendicular al plano que contiene el frente y la diagonal (lóbulo de perfil)."""
    u = dt.direction(float(seg["amplitud_phi"]), signo * float(seg["amplitud_e"]))
    n = _nrm(np.cross([0, 1.0, 0], u - u[1] * np.array([0, 1.0, 0])))
    n = n if n[2] >= 0 else -n
    return _nrm(0.88 * n + np.array([0, 0.47, 0]))


def _base_camara(D: Datos, tt):
    s = D.tramo(tt)
    if s is None or s == "fin":
        return D_GENERAL
    k = s.seg["tipo"]
    if k == "barrido_phi":
        return _dir(0, 56)  # desde arriba: el barrido horizontal se ve de perfil
    if k == "barrido_e":
        return _dir(62, 12)  # de lado: el barrido vertical se ve de perfil
    if k == "diagonales":
        return _normal_diagonal(s.seg, 1 if (tt - O_INI - s.t0) < (s.t1 - s.t0) / 2 else -1)
    if k == "circulo":
        return _dir(30, 24)
    return D_GENERAL


def direccion_camara(D: Datos, t):
    """Dirección de la cámara (desde el foco), con transiciones suavizadas de 1,4 s entre tramos."""
    ts = np.linspace(t - 0.7, t + 0.7, 15)
    w = np.exp(-0.5 * ((ts - t) / 0.35) ** 2)
    return _nrm(sum(wi * _base_camara(D, x) for wi, x in zip(w, ts)))


def proyectar(pts, cam, foco, va, aspect):
    f = _nrm(foco - cam)
    right = _nrm(np.cross(f, [0, 0, 1]))
    up = np.cross(right, f)
    v = pts - cam
    z = v @ f
    th = np.tan(np.deg2rad(va) / 2)
    return np.stack([(v @ right) / (z * th * aspect), (v @ up) / (z * th)], 1)  # NDC en [−1, 1]


def ndc_caja(caja):
    x0, y0, x1, y1 = VIEW
    w, h = x1 - x0, y1 - y0
    a, b, c, d = caja
    return (2 * (a - x0) / w - 1, 2 * (c - x0) / w - 1, 1 - 2 * (d - y0) / h, 1 - 2 * (b - y0) / h)


def aspecto():
    x0, y0, x1, y1 = VIEW
    return (x1 - x0) / (y1 - y0)


def ajustar(d, pts, va=VA, iters=30):
    """Foco y distancia mínimos que meten los puntos en la zona segura SAFE (proyección perspectiva)."""
    asp = aspecto()
    lo, hi, b, t = ndc_caja(SAFE)
    foco = pts.mean(0)
    dist = 6.0
    for _ in range(iters):
        cam = foco + dist * d
        p = proyectar(pts, cam, foco, va, asp)
        sx = (p[:, 0].max() - p[:, 0].min()) / (hi - lo)
        sy = (p[:, 1].max() - p[:, 1].min()) / (t - b)
        cx = (p[:, 0].max() + p[:, 0].min()) / 2 - (lo + hi) / 2
        cy = (p[:, 1].max() + p[:, 1].min()) / 2 - (b + t) / 2
        f = _nrm(-d)
        right = _nrm(np.cross(f, [0, 0, 1]))
        up = np.cross(right, f)
        th = np.tan(np.deg2rad(va) / 2)
        foco = foco + right * cx * dist * th * asp + up * cy * dist * th
        dist *= max(sx, sy) ** 0.85
    return foco, dist


def esquinas(D: Datos, margen=0.0):
    h = np.abs(D.pos).max(0) + MARCO_LADO / 2 + margen
    return np.array([[sx * h[0], 0, sz * h[2]] for sx in (-1, 1) for sz in (-1, 1)])


def puntos_encuadre(D: Datos, c):
    """Lo que debe verse entero: el globo, las esquinas de la matriz y la diana."""
    G = D.globo(c).reshape(-1, 3)
    G = G[np.linalg.norm(G, axis=1) > 0.04]
    diana = c["u0"] * R_DIANA + 0.06 * np.array([[1, 0, 0], [-1, 0, 0], [0, 0, 1], [0, 0, -1], [0, 1, 0], [0, -1, 0]])
    return np.vstack([G[:: max(1, len(G) // 1500)], esquinas(D), diana])


def plan_camara(D: Datos, tiempos):
    """Cámara de todos los cuadros: ajuste por cuadro, máximo móvil de la distancia (±0,5 s) y suavizado."""
    ds, focos, dists, nubes = [], [], [], []
    for t in tiempos:
        c = D.campo(t, completo=False)
        d = direccion_camara(D, t)
        nubes.append(puntos_encuadre(D, c))
        foco, dist = ajustar(d, nubes[-1])
        ds.append(d)
        focos.append(foco)
        dists.append(dist)
    fps = D.fps
    n = int(0.5 * fps)
    dists = gaussian_filter1d(maximum_filter1d(np.array(dists), 2 * n + 1), 0.25 * fps) * 1.03
    focos = gaussian_filter1d(np.array(focos), 0.35 * fps, axis=0)
    # el suavizado del foco puede sacar algo de la zona segura en las transiciones: alejar donde haga falta
    lo, hi, b, tp = ndc_caja(SAFE)
    cx, cy, hx, hy = (lo + hi) / 2, (b + tp) / 2, (hi - lo) / 2, (tp - b) / 2
    for _ in range(6):
        exceso = np.ones(len(dists))
        for j, (d, fo, di, P) in enumerate(zip(ds, focos, dists, nubes)):
            q = proyectar(P, fo + di * d, fo, VA, aspecto())
            exceso[j] = max(1.0, (q[:, 0].max() - cx) / hx, (cx - q[:, 0].min()) / hx, (q[:, 1].max() - cy) / hy,
                            (cy - q[:, 1].min()) / hy)
        if exceso.max() <= 1.0:
            break
        corr = np.maximum(gaussian_filter1d(maximum_filter1d(exceso, 2 * n + 1), 0.25 * fps), exceso)
        dists = dists * np.where(corr > 1.0, corr * 1.01, 1.0)
    fc, dic = ajustar(D_CERCANO, esquinas(D, 0.015))
    cc_ = cercano(D)
    out = []
    for t, d, fo, di in zip(tiempos, ds, focos, dists):
        k = 0.0 if cc_ is None else float(ease((t - cc_[0]) / 0.9) * (1 - ease((t - (cc_[1] - 0.9)) / 0.9)))
        dd = _nrm((1 - k) * d + k * D_CERCANO)
        fo2 = (1 - k) * fo + k * fc
        di2 = (1 - k) * di + k * dic
        if t < O_INI:  # título: acercamiento lento
            di2 *= 1.18 - 0.18 * ease(t / O_INI)
        out.append(dict(cam=fo2 + di2 * dd, foco=fo2, cercano=k))
    return out


# ----------------------------------------------------------------------------------------------- escena 3D
def _entorno():
    """Textura de entorno procedural (estudio claro con tres ventanas difusas) para la iluminación PBR."""
    H, W = 256, 512
    v = np.linspace(0, 1, H)[:, None]
    u = np.linspace(0, 1, W)[None, :]
    el, az = (0.5 - v) * np.pi, (u - 0.5) * 2 * np.pi

    def soft(a0, e0, w):
        return np.exp(-((((az - a0 + np.pi) % (2 * np.pi)) - np.pi) ** 2 + (el - e0) ** 2) / w ** 2)
    img = 0.55 + 0.35 * np.clip(np.sin(el), 0, 1) + 1.5 * soft(0.9, 0.6, 0.35) + 0.8 * soft(-1.7, 0.3, 0.45) \
        + 0.5 * soft(2.8, 0.8, 0.5)
    img = np.clip(img / img.max(), 0, 1)
    tex = pv.Texture((np.dstack([img * 0.99, img * 0.975, img * 0.955]) * 255).astype(np.uint8))
    tex.mipmap = True
    tex.interpolate = True
    return tex


def _pantalla(pos, ancho=1.15, alto=1.15):
    """Pantalla con huecos para los altavoces y un borde que se funde con el fondo (es infinita en el modelo)."""
    h = MARCO_LADO / 2
    xs, zs = np.unique(pos[:, 0]), np.unique(pos[:, 2])
    bx = np.sort(np.concatenate([np.linspace(-ancho / 2, ancho / 2, 261), xs - h, xs + h]))
    bz = np.sort(np.concatenate([np.linspace(-alto / 2, alto / 2, 201), zs - h, zs + h]))
    X, Z = np.meshgrid(bx, bz)
    g = pv.StructuredGrid(X, np.zeros_like(X), Z).extract_surface(algorithm="dataset_surface")
    cen = g.cell_centers().points
    hueco = np.zeros(g.n_cells, bool)
    for x0, _, z0 in pos:
        hueco |= (np.abs(cen[:, 0] - x0) < h) & (np.abs(cen[:, 2] - z0) < h)
    g = g.extract_cells(np.flatnonzero(~hueco)).extract_surface(algorithm="dataset_surface")
    p = g.points
    d = np.maximum(np.abs(p[:, 0]) / (ancho / 2), np.abs(p[:, 2]) / (alto / 2))
    t = ease((d - 0.62) / 0.38)
    c0, c1 = np.array(to_rgb(T["pantalla"])), np.array(to_rgb(T["fondo"]))
    g["rgb"] = (((1 - t)[:, None] * c0 + t[:, None] * c1) * 255).astype(np.uint8)
    return g


class Matriz:
    """Pantalla y los 64 PC68-4 (geometría de la ficha técnica, la misma del video del arreglo lineal)."""

    def __init__(self, pl, pos, radius):
        def mat(m, r):
            return dict(pbr=True, metallic=m, roughness=r, smooth_shading=True)
        pl.add_mesh(_pantalla(pos), scalars="rgb", rgb=True, lighting=False)
        marcos, aros, sus, torn, mov, ids = [], [], [], [], [], []
        for i, (x0, _, z0) in enumerate(pos):
            a = Altavoz(x0, radius)
            for m in [a.aro, a.sus, a.cono, a.domo, a.marco, *a.tornillos]:
                m.translate((0, 0, z0), inplace=True)
            marcos.append(a.marco)
            aros.append(a.aro)
            sus.append(a.sus)
            torn += a.tornillos
            for m in (a.cono, a.domo):
                mov.append(m)
                ids.append(np.full(m.n_points, i))
        pl.add_mesh(pv.merge(marcos), color="#1b1c1f", **mat(0.0, 0.42))
        pl.add_mesh(pv.merge(aros), color="#232427", **mat(0.0, 0.75))
        pl.add_mesh(pv.merge(sus), color="#26272a", **mat(0.0, 0.7))
        pl.add_mesh(pv.merge(torn), color="#b9bdc3", **mat(1.0, 0.32))
        self.conos = pv.merge(mov, merge_points=False)
        self.ids = np.concatenate(ids)
        self.conos["v"] = np.zeros(self.conos.n_points)
        # Phong (no PBR) en los conos: su color es el dato (velocidad instantánea)
        pl.add_mesh(self.conos, scalars="v", cmap=CMAP_P, clim=(-1, 1), show_scalar_bar=False, smooth_shading=True,
                    ambient=0.55, diffuse=0.5, specular=0.12, specular_power=25)

    def velocidad(self, val):
        self.conos["v"] = val[self.ids]


class Escena3D:
    def __init__(self, D: Datos, size):
        pv.global_theme.allow_empty_mesh = True
        self.D = D
        self.pl = pl = pv.Plotter(off_screen=True, window_size=size, lighting="none")
        pl.set_background(T["fondo"])
        pl.set_environment_texture(_entorno(), is_srgb=True)
        self.mz = Matriz(pl, D.pos, D.radius)
        u = D.map_u
        self.globo = pv.StructuredGrid(*(u[..., k] for k in range(3)))
        self.globo["db"] = np.zeros(self.globo.n_points)
        pl.add_mesh(self.globo, scalars="db", cmap=CMAP_DB, clim=(DB_MIN, DB_MAX), show_scalar_bar=False,
                    smooth_shading=True, ambient=0.5, diffuse=0.55, specular=0.15, specular_power=22, opacity=0.9)
        self.act_globo = pl.renderer.actors[list(pl.renderer.actors)[-1]]
        # referencia del plano horizontal (solo líneas: arco y marcas cada 30°; no es un suelo)
        th = np.deg2rad(np.linspace(-90, 90, 181))
        pl.add_mesh(pv.Spline(np.column_stack([np.sin(th), np.cos(th), 0 * th]) * (R_DIANA + 0.1), 181),
                    color=T["tinta3"], opacity=0.55, line_width=1.2, lighting=False)
        r0 = float(np.abs(D.pos[:, 0]).max() + MARCO_LADO / 2)
        for a in np.deg2rad([-60, -30, 0, 30, 60]):
            pl.add_mesh(pv.Line((r0 * np.sin(a), r0 * np.cos(a), 0),
                                ((R_DIANA + 0.1) * np.sin(a), (R_DIANA + 0.1) * np.cos(a), 0)),
                        color=T["tinta3"], opacity=0.3, line_width=1.0, lighting=False)
        self.rayo = pv.Line((0, 0, 0), (0, 1, 0), resolution=1)
        pl.add_mesh(self.rayo, color=T["acento"], line_width=2.6, lighting=False)
        self.diana = pv.Sphere(radius=0.04, theta_resolution=40, phi_resolution=40)
        self.diana_base = self.diana.points.copy()
        pl.add_mesh(self.diana, color=T["acento"], smooth_shading=True, ambient=0.45, diffuse=0.6, specular=0.4)
        for p_, col_, it in (((3, 6, 7), "#fff6ea", 0.6), ((-5, 5, 2), "#eef3ff", 0.4), ((0, -2, 6), "#ffffff", 0.25),
                             ((1, 7, -3), "#ffffff", 0.2)):
            pl.add_light(pv.Light(position=p_, focal_point=(0, 0.5, 0), color=col_, intensity=it,
                                  light_type="scene light"))
        pl.enable_depth_peeling(4)
        pl.enable_ssao(radius=0.035, bias=0.002, kernel_size=48, blur=True)
        pl.enable_anti_aliasing("ssaa")

    def actualizar(self, c, cam):
        G = self.D.globo(c)
        self.globo.points = np.stack([G[..., k].ravel(order="F") for k in range(3)], 1)
        self.globo["db"] = np.clip(c["dbm"], DB_MIN, DB_MAX).ravel(order="F")
        self.mz.velocidad(c["vel"])
        u0 = c["u0"]
        self.rayo.points = np.array([u0 * 0.06, u0 * R_DIANA])
        self.diana.points = self.diana_base + u0 * R_DIANA
        self.act_globo.GetProperty().SetOpacity(0.9 - 0.7 * cam["cercano"])  # globo atenuado en el plano cercano
        cm = self.pl.camera
        cm.position, cm.focal_point, cm.up, cm.view_angle = tuple(cam["cam"]), tuple(cam["foco"]), (0, 0, 1), VA

    def render(self, c, cam):
        self.actualizar(c, cam)
        self.pl.renderer.ResetCameraClippingRange()
        self.pl.render()
        return self.pl.screenshot(return_img=True)


class Inserto:
    """Matriz vista de frente (proyección paralela): patrón de velocidad de los 64 conos."""

    def __init__(self, D: Datos, size):
        self.pl = pl = pv.Plotter(off_screen=True, window_size=(size, size), lighting="none")
        pl.set_background(T["tarjeta"])
        pl.set_environment_texture(_entorno(), is_srgb=True)
        self.mz = Matriz(pl, D.pos, D.radius)
        for p_, it in (((2, 6, 5), 0.6), ((-3, 5, 1), 0.35), ((0, 6, -3), 0.2)):
            pl.add_light(pv.Light(position=p_, focal_point=(0, 0, 0), color="#ffffff", intensity=it,
                                  light_type="scene light"))
        pl.enable_ssao(radius=0.01, bias=0.001, kernel_size=32, blur=True)
        pl.enable_anti_aliasing("ssaa")
        pl.enable_parallel_projection()
        cm = pl.camera
        cm.position, cm.focal_point, cm.up = (0, 3, 0), (0, 0, 0), (0, 0, 1)  # desde el frente: φ+ a la derecha
        cm.parallel_scale = float(esquinas(D, 0.0)[:, 0].max() * 1.06)

    def render(self, c):
        self.mz.velocidad(c["vel"])
        self.pl.renderer.ResetCameraClippingRange()
        self.pl.render()
        return self.pl.screenshot(return_img=True)


# ----------------------------------------------------------------------------------------------- composición
def px(x0, y0, w, h):
    return [x0 / 1920, 1 - (y0 + h) / 1080, w / 1920, h / 1080]


class Lienzo:
    def __init__(self, D: Datos, plan, res=1080):
        self.D, self.plan = D, plan
        self.F = F = textos_fijos(D)
        self.dur = D.duracion_video
        k = res / 1080
        self.fig = fig = plt.figure(figsize=(19.2, 10.8), dpi=100 * k, facecolor=T["fondo"])
        x0, y0, x1, y1 = VIEW
        self.e3 = Escena3D(D, (int((x1 - x0) * k), int((y1 - y0) * k)))
        self.ins = Inserto(D, int(250 * k))
        ax = fig.add_axes(px(x0, y0, x1 - x0, y1 - y0))
        ax.axis("off")
        self.im3 = ax.imshow(np.zeros((10, 10, 3), np.uint8), interpolation="none")
        # cabecera
        fig.text(64 / 1920, 1 - 40 / 1080, F["cabecera"][0], fontsize=30, weight="bold", color=T["tinta"], va="top")
        fig.text(64 / 1920, 1 - 88 / 1080, F["cabecera"][1], fontsize=15.5, color=T["tinta2"], va="top")
        # rótulo de tramo (animado)
        self.r_num = fig.text(0, 0, "", fontsize=16, weight="bold", color="white", ha="center", va="center", zorder=6,
                              bbox=dict(boxstyle="circle,pad=0.42", fc=T["acento"], ec="none"))
        self.r_tit = fig.text(0, 0, "", fontsize=24, weight="bold", color=T["acento"], va="center")
        self.r_des = fig.text(0, 0, "", fontsize=15, color=T["tinta2"], va="center")
        # título inicial
        self.t_big = fig.text(1226 / 1920, 1 - 330 / 1080, "", fontsize=40, weight="bold", color=T["tinta"],
                              va="top", linespacing=1.15, zorder=50)
        self.t_sub = fig.text(1228 / 1920, 1 - 470 / 1080, "", fontsize=17, color=T["tinta2"], va="top",
                              linespacing=1.5, zorder=50)
        tf = F["tarjetas"]
        # inserto
        self.axi = fig.add_axes(px(56, 664, 250, 250))
        self.axi.set_xticks([])
        self.axi.set_yticks([])
        for s in self.axi.spines.values():
            s.set_color(T["linea"])
        self.imi = self.axi.imshow(np.zeros((10, 10, 3), np.uint8), interpolation="none")
        self.ti1 = fig.text(58 / 1920, 1 - 638 / 1080, tf[11], fontsize=12.5, weight="semibold", color=T["tinta"],
                            va="top")
        self.ti2 = fig.text(58 / 1920, 1 - 918 / 1080, "φ +  →", fontsize=11, color=T["tinta3"], va="top")
        # leyenda inferior
        lg = F["leyenda"]
        self._barra(64, 975, 300, CMAP_DB, (DB_MIN, DB_MAX), [-30, -20, -10, 0], ["−30", "−20", "−10", "0 dB"], lg[0])
        self._barra(470, 975, 220, CMAP_P, (-1, 1), [-1, 0, 1], ["−máx", "0", "+máx"], lg[1])
        for j, y in enumerate((965, 988, 1011)):
            fig.text(770 / 1920, 1 - y / 1080, lg[2 + j], fontsize=11.5, color=T["tinta2"], va="top")
        # tarjetas
        for (a, b, w, h) in ((1200, 150, 680, 452), (1200, 620, 680, 320)):
            fig.patches.append(FancyBboxPatch((a / 1920, 1 - (b + h) / 1080), w / 1920, h / 1080,
                                              transform=fig.transFigure, boxstyle="round,pad=0,rounding_size=0.007",
                                              facecolor=T["tarjeta"], edgecolor=(0, 0, 0, 0.06), lw=1, zorder=-1))
        self.card_txt = []

        def tx(x, y, s, **kw):
            self.card_txt.append(fig.text(x / 1920, 1 - y / 1080, s, va="top", **kw))
            return self.card_txt[-1]
        tx(1226, 168, tf[0], fontsize=16, weight="semibold", color=T["tinta"])
        tx(1226, 194, tf[1], fontsize=11.5, color=T["tinta2"])
        self.axm = ax = fig.add_axes(px(*MAPA))
        self.imm = ax.imshow(np.zeros((len(D.map_e), len(D.map_phi))), extent=[-90, 90, -90, 90], origin="lower",
                             cmap=CMAP_DB, vmin=DB_MIN, vmax=DB_MAX, interpolation="bilinear")
        self._estilo(ax)
        ax.set_xticks([-90, -45, 0, 45, 90])
        ax.set_yticks([-90, -45, 0, 45, 90])
        ax.set_xticklabels(["−90", "−45", "0", "45", "90"])
        ax.set_yticklabels(["−90", "−45", "0", "45", "90"])
        ax.set_xlabel("horizontal φ (°)", fontsize=11, color=T["tinta2"], labelpad=2)
        ax.set_ylabel("elevación e (°)", fontsize=11, color=T["tinta2"], labelpad=0)
        tray = D.trayectoria
        ax.plot(tray[:, 0], tray[:, 1], color="white", lw=1.0, alpha=0.55, ls=(0, (2, 2)))
        self.hecho, = ax.plot([], [], color="white", lw=1.6, alpha=0.95)
        self.circ, = ax.plot([], [], color=T["acento"], lw=2)
        self.mk, = ax.plot([], [], "+", color=T["acento"], ms=13, mew=2.2)
        self.mkp, = ax.plot([], [], "o", mfc="none", mec=T["tinta"], ms=8, mew=1.4)
        self.tt = np.linspace(0, 2 * np.pi, 100)
        tx(1262, 574, tf[2], fontsize=10.5, color=T["tinta3"])

        def lab(y, s):
            return tx(1622, y, s, fontsize=12, color=T["tinta2"])

        def val(y, fs=20):
            return tx(1622, y, "", fontsize=fs, color=T["tinta"], weight="semibold")
        lab(232, tf[3])
        self.v_obj = val(252)
        lab(302, tf[4])
        self.v_pk = val(322)
        self.v_dif = tx(1622, 356, "", fontsize=11.5, color=T["tinta3"])
        lab(398, tf[5])
        lab(416, tf[6])
        self.v_ac = val(438, 26)
        self.v_ac2 = tx(1622, 478, "", fontsize=11, color=T["tinta3"], linespacing=1.5)
        tx(1226, 638, tf[7], fontsize=16, weight="semibold", color=T["tinta"])
        tx(1226, 664, tf[8], fontsize=11.5, color=T["tinta2"])
        R = D.R
        self.axh = ax = fig.add_axes(px(*PLANTA))
        self.imh = ax.imshow(np.zeros((len(D.yd), len(D.xl))), extent=[-R, R, R, 0], origin="upper", cmap=CMAP_P,
                             vmin=-CAMPO_LIM, vmax=CAMPO_LIM, interpolation="bilinear")
        ax.set_facecolor(T["gris"])
        self._estilo(ax)
        ax.set_xticks([-R, 0, R])
        ax.set_yticks([0, R])
        ax.set_xticklabels([f"−{_gk(R)}", "0", _gk(R)])
        ax.set_title(tf[9], fontsize=11, color=T["tinta2"], loc="left", pad=3)
        hx = float(np.abs(D.pos[:, 0]).max() + MARCO_LADO / 2)
        ax.plot([-hx, hx], [0, 0], color=T["tinta"], lw=4.5, solid_capstyle="butt")
        self.lh, = ax.plot([], [], color=T["acento"], lw=1.3, ls=(0, (4, 3)))
        a = np.linspace(0, np.pi, 200)
        ax.plot(R * np.cos(a), R * np.sin(a), color=T["tinta3"], lw=0.7)
        ax.set_xlim(-R, R)
        ax.set_ylim(R, 0)
        ax.text(0.97 * R, 0.95 * R, "φ + →", fontsize=9.5, color=T["tinta2"], ha="right", va="bottom")
        self.axv = ax = fig.add_axes(px(*VERTICAL))
        self.imv = ax.imshow(np.zeros((len(D.vz), len(D.vs))), extent=[0, R, D.vz[0], D.vz[-1]], origin="lower",
                             cmap=CMAP_P, vmin=-CAMPO_LIM, vmax=CAMPO_LIM, interpolation="bilinear")
        ax.set_facecolor(T["gris"])
        self._estilo(ax)
        ax.set_xticks([0, R])
        ax.set_xticklabels(["0", _gk(R)])
        ax.set_yticks([-2, 0, 2])
        ax.set_yticklabels(["−2", "0", "2"])
        ax.set_title(tf[10], fontsize=11, color=T["tinta2"], loc="left", pad=3)
        hz = float(np.abs(D.pos[:, 2]).max() + MARCO_LADO / 2)
        ax.plot([0, 0], [-hz, hz], color=T["tinta"], lw=4.5, solid_capstyle="butt")
        self.lv, = ax.plot([], [], color=T["acento"], lw=1.3, ls=(0, (4, 3)))
        a = np.linspace(-np.pi / 2, np.pi / 2, 200)
        ax.plot(R * np.cos(a), R * np.sin(a), color=T["tinta3"], lw=0.7)
        ax.set_xlim(0, R)
        ax.set_ylim(D.vz[0], D.vz[-1])
        # nota al pie
        self.pie = [fig.text(1200 / 1920, 1 - y / 1080, s, fontsize=11, color=T["tinta3"], va="top")
                    for y, s in zip((958, 979, 1000, 1021), F["pie"])]
        # cierre
        self.fin = fig.text(70 / 1920, 1 - 280 / 1080, "", fontsize=19, color=T["tinta"], va="top", linespacing=1.7,
                            zorder=50)
        self.fin_t = fig.text(70 / 1920, 1 - 220 / 1080, "", fontsize=30, weight="bold", color=T["tinta"], va="top",
                              zorder=50)
        self.velo_im = self._velo([0, 0, 1, 1], 60)
        self.velo_d_im = self._velo(px(1190, 140, 720, 935), 40)
        self.velo3_im = self._velo(px(x0, y0, x1 - x0, y1 - y0), 4)

    def _velo(self, rect, z):
        ax = self.fig.add_axes(rect, zorder=z)
        ax.axis("off")
        im = ax.imshow(np.zeros((2, 2, 4)), extent=[0, 1, 0, 1], aspect="auto")
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        return im

    def _barra(self, x, y, w, cmap, lim, ticks, labels, titulo):
        cax = self.fig.add_axes(px(x, y, w, 11))
        cb = self.fig.colorbar(plt.cm.ScalarMappable(cmap=cmap, norm=plt.Normalize(*lim)), cax=cax,
                               orientation="horizontal")
        cb.outline.set_visible(False)
        cb.set_ticks(ticks)
        cb.set_ticklabels(labels)
        cax.tick_params(labelsize=10, colors=T["tinta2"], length=2, pad=2)
        self.fig.text(x / 1920, 1 - (y - 24) / 1080, titulo, fontsize=11.5, color=T["tinta2"], va="top")

    def _estilo(self, ax):
        ax.tick_params(labelsize=9.5, colors=T["tinta2"], length=2, pad=2)
        for s in ax.spines.values():
            s.set_color(T["tinta3"])
            s.set_linewidth(0.7)

    def _rotulo(self, t, txt):
        s = self.D.tramo(t)
        vis = s not in (None, "fin")
        for o in (self.r_num, self.r_tit, self.r_des):
            o.set_visible(vis)
        if not vis:
            return
        a = ease((t - (O_INI + s.t0)) / 0.5)
        x, y = 64 + (1 - a) * 30, 178
        num, tit, des = txt["rotulo"]
        has = bool(num)
        self.r_num.set_position(((x + 18) / 1920, 1 - (y + 1) / 1080))
        self.r_num.set_text(num)
        self.r_num.set_visible(has)
        self.r_num.set_alpha(a)
        self.r_num.get_bbox_patch().set_alpha(a)
        xt = x + (50 if has else 0)
        self.r_tit.set_position((xt / 1920, 1 - y / 1080))
        self.r_tit.set_text(tit)
        self.r_tit.set_alpha(a)
        self.r_des.set_position((xt / 1920, 1 - (y + 34) / 1080))
        self.r_des.set_text(des)
        self.r_des.set_alpha(a)

    def dibujar(self, i, t):
        D = self.D
        c = D.campo(t)
        cam = self.plan[i]
        txt = textos_cuadro(D, t)
        self.im3.set_data(self.e3.render(c, cam))
        mostrar_ins = cam["cercano"] < 0.05 and t >= O_INI
        for o in (self.axi, self.ti1, self.ti2):
            o.set_visible(mostrar_ins)
        if mostrar_ins:
            self.imi.set_data(self.ins.render(c))
        self.imm.set_data(c["dbm"])
        phi, e, u0 = c["phi"], c["e"], c["u0"]
        t1 = np.array([1.0, 0, 0]) if abs(u0[0]) < 0.9 else np.array([0, 0, 1.0])
        e1 = _nrm(np.cross(u0, t1))
        e2 = np.cross(u0, e1)
        a = np.deg2rad(float(D.cfg["evaluacion"]["brillante_deg"]))  # zona brillante de evaluación
        ring = np.cos(a) * u0 + np.sin(a) * (np.cos(self.tt)[:, None] * e1 + np.sin(self.tt)[:, None] * e2)
        self.circ.set_data(*ang_l(ring))
        self.mk.set_data([phi], [e])
        self.mkp.set_data([c["pico"][0]], [c["pico"][1]])
        n = c["k"] + 1 if t >= O_INI else 0
        self.hecho.set_data(D.trayectoria[:n, 0], D.trayectoria[:n, 1])
        self.imh.set_data(c["camp_h"])
        self.imv.set_data(c["camp_v"])
        ph, er = np.deg2rad(phi), np.deg2rad(e)
        R = D.R
        self.lh.set_data([0, R * np.sin(ph) * np.cos(er)], [0, R * np.cos(ph) * np.cos(er)])
        self.lv.set_data([0, R * np.cos(er)], [0, R * np.sin(er)])
        self.v_obj.set_text(txt["pedida"])
        self.v_pk.set_text(txt["maximo"])
        self.v_dif.set_text(txt["dif"])
        self.v_ac.set_text(txt["contraste"])
        self.v_ac2.set_text(txt["contraste_2"])
        self._rotulo(t, txt)
        # título y cierre
        a_tit = 1 - ease((t - (O_INI - 0.8)) / 0.8) if t < O_INI else 0.0
        self.t_big.set_text(self.F["titulo"][0] if a_tit > 0 else "")
        self.t_big.set_alpha(a_tit)
        self.t_sub.set_text(self.F["titulo"][1] if a_tit > 0 else "")
        self.t_sub.set_alpha(a_tit)
        a_cards = ease((t - (O_INI - 1.0)) / 0.8)
        for o in [*self.card_txt, *self.pie]:
            o.set_alpha(a_cards)
        rgb = np.array(to_rgb(T["fondo"]))
        self.velo_d_im.set_data(np.broadcast_to(np.r_[rgb, 1 - a_cards], (2, 2, 4)).copy())
        a_fin = ease((t - (O_INI + D.dur)) / 0.8)
        self.fin_t.set_text(self.F["cierre"][0] if a_fin > 0 else "")
        self.fin.set_text(self.F["cierre"][1] if a_fin > 0 else "")
        self.fin_t.set_alpha(a_fin)
        self.fin.set_alpha(a_fin)
        self.velo3_im.set_data(np.broadcast_to(np.r_[rgb, 0.9 * a_fin], (2, 2, 4)).copy())
        alfa = max(0.0, 1 - t / 0.6, 1 - (self.dur - t) / 0.6)  # fundido de entrada y salida
        self.velo_im.set_data(np.broadcast_to(np.r_[rgb, alfa], (2, 2, 4)).copy())
        self.fig.canvas.draw()
        return np.asarray(self.fig.canvas.buffer_rgba())[..., :3].copy()

    def textos_dibujados(self) -> dict:
        """Lo que quedó escrito en los artistas dinámicos (para comprobar que coincide con ``textos_cuadro``)."""
        return {"pedida": self.v_obj.get_text(), "maximo": self.v_pk.get_text(), "dif": self.v_dif.get_text(),
                "contraste": self.v_ac.get_text(), "contraste_2": self.v_ac2.get_text(),
                "rotulo": [self.r_num.get_text() if self.r_num.get_visible() else "",
                           self.r_tit.get_text() if self.r_tit.get_visible() else "",
                           self.r_des.get_text() if self.r_des.get_visible() else ""]}


# ----------------------------------------------------------------------------------------------- manifiesto y storyboard
def tiempos(D: Datos):
    return np.arange(int(round(D.duracion_video * D.fps))) / D.fps


def manifiesto(D: Datos) -> dict:
    ts = tiempos(D)
    return {"fuentes": {"configuracion": str(dt.CONFIG.relative_to(dt.ABF_ROOT)),
                        "resultados": str(dt.RESULTADOS.relative_to(dt.ABF_ROOT)),
                        "banco_sha256": D.resumen["banco_sha256"]},
            "fijos": textos_fijos(D),
            "escalas": {"db": [DB_MIN, DB_MAX], "campo_lim": CAMPO_LIM, "pmax": dt.PMAX, "r_globo_m_escena": R_GLOBO,
                        "ciclo_s": dt.CICLO_S, "r_min_m": dt.R_MIN},
            "video": {"duracion_s": D.duracion_video, "fps": D.fps, "titulo_s": O_INI, "cierre_s": O_FIN,
                      "cercano_s": cercano(D), "fotogramas_s": FOTOGRAMAS},
            "cuadros": [dict(t=round(float(t), 4), **textos_cuadro(D, float(t))) for t in ts]}


def storyboard(D: Datos) -> str:
    F = textos_fijos(D)
    cc_ = cercano(D)
    L = ["# Storyboard: haz de la matriz 8 × 8", "",
         "Generado por `python -m electroacoustic_simulator.animacion.matriz.render --storyboard`. Todas las cifras "
         "salen de `results/matriz_8x8/` y `examples/matriz_8x8.json` de AcousticBeamforming.", "",
         "| Tiempo (s) | Tramo | Qué se ve | Cámara |", "|---|---|---|---|",
         f"| 0–{_gk(O_INI)} | Título | «{F['titulo'][0].replace(chr(10), ' ')}». Haz al frente (cuadro 0). "
         "| General, acercamiento lento |"]
    cams = {"fijo": "General (38°, 20°)", "barrido_phi": "Desde arriba (0°, 56°): barrido de perfil",
            "barrido_e": "De lado (62°, 12°): barrido de perfil", "diagonales": "Normal al plano de cada diagonal",
            "circulo": "Tres cuartos (30°, 24°)"}
    for s in D.tramos:
        a, b = O_INI + s.t0, O_INI + s.t1
        cam = cams[s.seg["tipo"]]
        if s.seg["tipo"] == "circulo" and cc_:
            cam += f"; plano cercano de la matriz {es(cc_[0])}–{es(cc_[1])} s (globo al 20 %)"
        L.append(f"| {es(a)}–{es(b)} | {s.numero or '—'} {s.titulo} | {s.descripcion} | {cam} |")
    L.append(f"| {es(O_INI + D.dur)}–{es(D.duracion_video)} | Cierre | {F['cierre'][0]}: "
             f"{F['cierre'][1].replace(chr(10), ' ')} | General, escena velada |")
    L += ["", "Elementos permanentes: escena 3D (matriz, globo, rayo y diana), inserto de la matriz vista de frente, "
          "tarjeta «Hacia dónde apunta» (mapa del hemisferio con trayectoria fantasma, cifras del cuadro), tarjeta "
          "«Presión instantánea» (planta y corte vertical) y notas al pie.", ""]
    return "\n".join(L) + "\n"


# ----------------------------------------------------------------------------------------------- ejecución
def nombre_fotograma(t):
    return f"fotograma_{t:05.2f}s".replace(".", ",")


def video(D: Datos, res, salida: Path, n0, n1):
    ts = tiempos(D)
    plan = plan_camara(D, ts)
    L = Lienzo(D, plan, res)
    w, h = (1920, 1080) if res == 1080 else (1280, 720)
    cmd = ["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r",
           f"{D.fps:g}", "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p",
           "-movflags", "+faststart", str(salida)]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t_ini = time.time()
    for i in range(n0, n1):
        img = L.dibujar(i, ts[i])
        pr.stdin.write(np.ascontiguousarray(img[:h, :w]).tobytes())
        if (i - n0) % 60 == 0:
            print(f"[{salida.name}] {i - n0}/{n1 - n0}  {(time.time() - t_ini) / max(i - n0, 1):.2f} s/cuadro",
                  flush=True)
    pr.stdin.close()
    pr.wait()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--res", type=int, default=1080, choices=[720, 1080])
    ap.add_argument("--storyboard", action="store_true", help="solo storyboard.md y textos.json")
    ap.add_argument("--solo-fotogramas", action="store_true")
    ap.add_argument("--instantes", default="", help="cuadros sueltos, p. ej. 8.37,31.5 (a results/…/revision/)")
    ap.add_argument("--trabajos", type=int, default=4)
    ap.add_argument("--segmento", default="")  # "i/n" (uso interno)
    ap.add_argument("--salida", default="")
    a = ap.parse_args(argv)
    D = Datos()
    n_tot = len(tiempos(D))
    if a.segmento:
        i, n = map(int, a.segmento.split("/"))
        cortes = np.round(np.linspace(0, n_tot, n + 1)).astype(int)
        video(D, a.res, Path(a.salida), cortes[i], cortes[i + 1])
        return
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "textos.json").write_text(json.dumps(manifiesto(D), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (OUT / "storyboard.md").write_text(storyboard(D), encoding="utf-8")
    if a.storyboard:
        return
    ts = tiempos(D)
    if a.instantes or not a.segmento:
        lista = [float(s) for s in a.instantes.split(",")] if a.instantes else FOTOGRAMAS
        d = OUT / ("revision" if a.instantes else "fotogramas")
        d.mkdir(exist_ok=True)
        plan = plan_camara(D, ts)
        L = Lienzo(D, plan, 1080)
        for s in lista:
            i = int(round(s * D.fps))
            Image.fromarray(L.dibujar(i, ts[i])).save(d / f"{nombre_fotograma(ts[i])}.png", optimize=True)
            print(d / f"{nombre_fotograma(ts[i])}.png", flush=True)
        del L
        if a.instantes or a.solo_fotogramas:
            return
    # video por segmentos en procesos independientes y concatenación sin recodificar
    cache = OUT / "_cache"
    cache.mkdir(exist_ok=True)
    n = max(a.trabajos, 1)
    partes = [cache / f"parte_{i:02d}.mp4" for i in range(n)]
    procs = [subprocess.Popen([sys.executable, "-m", "electroacoustic_simulator.animacion.matriz.render",
                               "--res", str(a.res), "--segmento", f"{i}/{n}", "--salida", str(p)])
             for i, p in enumerate(partes)]
    if any(p.wait() for p in procs):
        raise SystemExit("falló un segmento del video")
    lista = cache / "partes.txt"
    lista.write_text("".join(f"file '{p.name}'\n" for p in partes), encoding="utf-8")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lista), "-c", "copy",
                    "-movflags", "+faststart", str(OUT / "haz_matriz.mp4")], check=True)
    print(OUT / "haz_matriz.mp4")


if __name__ == "__main__":
    main()
