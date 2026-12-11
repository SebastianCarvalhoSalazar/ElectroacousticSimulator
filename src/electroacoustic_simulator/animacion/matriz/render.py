"""Video: dirigir el sonido con una matriz 8 × 8 de Dayton PC68-4, explicado de principio a fin (≈ 2 min 18 s).

Capítulos (``guion.py``): gancho, el problema, un altavoz, superposición, límites físicos, altavoces reales,
diseño robusto, dirección a voluntad y resumen. Todo lo que se ve sale de lo publicado en AcousticBeamforming
(``datos.py``) y del modelo ``propagation.baffled_piston``; ver ``docs/animacion_matriz.md``.

Uso (desde la raíz del repositorio)::

    python -m electroacoustic_simulator.animacion.matriz.render                 # MP4 es + en, fotogramas, textos
    python -m electroacoustic_simulator.animacion.matriz.render --storyboard    # solo storyboard.md y textos*.json
    python -m electroacoustic_simulator.animacion.matriz.render --instantes 25,40 --idioma es   # cuadros sueltos

Salida: results/animacion_matriz/{haz_matriz.mp4, haz_matriz_en.mp4, fotogramas/, fotogramas_en/,
storyboard.md, textos.json, textos_en.json}

Convención de ángulos en todas las vistas (vistas desde el frente): φ > 0 hacia la derecha del oyente (= −x del
modelo), e > 0 hacia arriba.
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
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.colors import to_rgb  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Rectangle  # noqa: E402
from PIL import Image  # noqa: E402

from . import guion as gu  # noqa: E402
from . import textos as tx  # noqa: E402
from .datos import CAMPO_LIM, DB_MAX, DB_MIN, Datos, ejes_planos  # noqa: E402
from .escena3d import CMAP_DB, CMAP_P, T, Escena3D, ease  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "results" / "animacion_matriz"
FPS = 30

for _f in font_manager.findSystemFonts():
    if "Inter" in Path(_f).name and "Display" not in Path(_f).name:
        font_manager.fontManager.addfont(_f)
plt.rcParams.update({"font.family": "Inter", "axes.unicode_minus": True, "mathtext.fontset": "dejavusans"})

VA = 24.0  # ángulo de visión vertical (°)
VIEW = (0, 120, 1270, 985)  # escena 3D (px de la maqueta 1920 × 1080)
SAFE = (30, 250, 1255, 975)  # aquí caben matriz, planos y cúpula (debajo del rótulo de capítulo)
CARDS = {"teoria": (1290, 150, 600, 268), "filtros": (1290, 432, 600, 300), "resultado": (1290, 746, 600, 230)}
FASORES = (1318, 500, 214, 214)  # x, y, ancho, alto
EXC = (1318, 940, 380, 10)  # barra de excursión
FOTOGRAMAS = {"gancho": 3.0, "problema": 9.0, "piston": 7.0, "superposicion": 12.0, "limites_250": 3.0,
              "limites_3150": 15.0, "reales": 11.0, "robusto": 6.0, "direccion": 4.37, "resumen": 5.0}
REVISION = ("piston", "superposicion", "limites_3150", "reales", "direccion")


def t_fotograma(nombre):
    cid = nombre.split("_")[0]
    return round((gu.inicio(cid) + FOTOGRAMAS[nombre]) * FPS) / FPS


def px(x0, y0, w, h):
    return [x0 / 1920, 1 - (y0 + h) / 1080, w / 1920, h / 1080]


# ----------------------------------------------------------------------------------------------- cámara
def _dir(az, el):
    a, e = np.deg2rad(az), np.deg2rad(el)
    return np.array([np.sin(a) * np.cos(e), np.cos(a) * np.cos(e), np.sin(e)])


def _nrm(v):
    return v / np.linalg.norm(v)


def proyectar(pts, cam, foco, va, aspect):
    f = _nrm(foco - cam)
    right = _nrm(np.cross(f, [0, 0, 1]))
    up = np.cross(right, f)
    v = pts - cam
    z = v @ f
    th = np.tan(np.deg2rad(va) / 2)
    return np.stack([(v @ right) / (z * th * aspect), (v @ up) / (z * th)], 1)


def aspecto():
    x0, y0, x1, y1 = VIEW
    return (x1 - x0) / (y1 - y0)


def ndc_caja(caja):
    x0, y0, x1, y1 = VIEW
    w, h = x1 - x0, y1 - y0
    a, b, c, d = caja
    return (2 * (a - x0) / w - 1, 2 * (c - x0) / w - 1, 1 - 2 * (d - y0) / h, 1 - 2 * (b - y0) / h)


def puntos_encuadre(R):
    """Lo que debe verse entero: la cúpula (con su borde) y la matriz."""
    from acoustic_beamforming.steering import hemisphere_points
    th = np.linspace(0, 2 * np.pi, 73)
    return np.vstack([R * hemisphere_points(300), np.column_stack([R * np.cos(th), 0 * th, R * np.sin(th)])])


def ajustar(d, pts, va=VA, iters=40):
    asp = aspecto()
    lo, hi, b, t = ndc_caja(SAFE)
    foco, dist = pts.mean(0), 15.0
    for _ in range(iters):
        p = proyectar(pts, foco + dist * d, foco, va, asp)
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


def camara(D, t):
    az, el = gu.camara_angulos(t)
    d = _dir(az, el)
    foco, dist = ajustar(d, puntos_encuadre(D.R))
    return dict(cam=foco + dist * d, foco=foco, va=VA, az=float(az), el=float(el))


# planos visibles en cada tramo de la trayectoria: el que contiene el movimiento del haz. En diagonales y círculo
# la cámara está baja y ladeada detrás de la matriz: el plano horizontal quedaría de canto, se muestra el vertical.
PLANOS_TRAMO = {"fijo": (1.0, 0.0), "barrido_phi": (1.0, 0.0), "barrido_e": (0.0, 1.0),
                "diagonales": (0.0, 1.0), "circulo": (0.0, 1.0)}


def planos_tray(D, k):
    """Opacidad de los dos planos en el cuadro k de la trayectoria, con fundido de ±0,3 s entre tramos."""
    seg = D.r["segmento"]
    tray = D.cfg["trayectoria"]
    ks = np.clip(np.arange(k - 9, k + 10), 0, len(seg) - 1)
    a = np.mean([PLANOS_TRAMO[tray[int(seg[j])]["tipo"]] for j in ks], axis=0)
    return tuple(float(x) for x in a)


def de_frente(normal, d):
    """0 si el plano se ve de canto (|n·d| ≤ 0,15), 1 si se ve de frente (|n·d| ≥ 0,35); suave entre ambos."""
    x = float(np.clip((abs(float(np.dot(normal, d))) - 0.15) / 0.2, 0, 1))
    return x * x * (3 - 2 * x)


def visibilidad(D, it, c=None):
    cid = it.cap.cid
    planos = tuple(float(x) for x in it.cap.planos)
    if cid == "direccion" and c is not None:
        # tramo de la trayectoria y, como la cámara y u0 se mueven, se apaga el plano que quedaría de canto
        d = _dir(*gu.camara_angulos(it.t))
        normales = ejes_planos(c["est"].u0)[::-1]  # plano k contiene u0 y ejes[k]: su normal es el otro eje
        planos = tuple(a * de_frente(n, d) for a, n in zip(planos_tray(D, int(c["est"].extra["k"])), normales))
    v = {"planos": planos, "control": cid == "problema",
         "control_alfa": 1.0}
    if cid == "limites" and it.paso == 2:
        v["rejilla"] = D.cap["casos"]["rejilla"]["phi_rejilla_deg"][f"{D.cfg_cap['frecuencias_Hz'][2]:g}"]
    return v


# ----------------------------------------------------------------------------------------------- lienzo
class Lienzo:
    def __init__(self, D: Datos, lang: str, res: int = 1080):
        self.D, self.lang = D, lang
        self.F = F = tx.fijos(D, lang)
        k = res / 1080
        self.fig = fig = plt.figure(figsize=(19.2, 10.8), dpi=100 * k, facecolor=T["fondo"])
        x0, y0, x1, y1 = VIEW
        ax = fig.add_axes(px(x0, y0, x1 - x0, y1 - y0))
        ax.axis("off")
        # lienzo inicial del mismo tamaño que la imagen 3D: imshow fija su extensión con la primera imagen
        self.im3 = ax.imshow(np.zeros((int((y1 - y0) * k), int((x1 - x0) * k), 3), np.uint8), interpolation="none")
        self.velo3 = self._velo(px(x0, y0, x1 - x0, y1 - y0), 4)
        fig.text(64 / 1920, 1 - 36 / 1080, F["cabecera"][0], fontsize=28, weight="bold", color=T["tinta"], va="top",
                 zorder=10)
        fig.text(64 / 1920, 1 - 82 / 1080, F["cabecera"][1], fontsize=15, color=T["tinta2"], va="top", zorder=10)
        # rótulo de capítulo
        self.r_num = fig.text(0, 0, "", fontsize=16, weight="bold", color="white", ha="center", va="center", zorder=12,
                              bbox=dict(boxstyle="circle,pad=0.42", fc=T["acento"], ec="none"))
        self.r_tit = fig.text(0, 0, "", fontsize=25, weight="bold", color=T["acento"], va="center", zorder=12)
        self.r_sub = fig.text(0, 0, "", fontsize=15.5, color=T["tinta"], va="center", zorder=12)
        self.r_sub2 = fig.text(0, 0, "", fontsize=13, color=T["tinta2"], va="center", zorder=12)
        # tarjetas
        self.cards, self.card_titles = {}, {}
        nombres = {"teoria": F["tarjetas"][0], "filtros": F["tarjetas"][1], "resultado": F["tarjetas"][2]}
        for key, (a, b, w, h) in CARDS.items():
            p = FancyBboxPatch((a / 1920, 1 - (b + h) / 1080), w / 1920, h / 1080, transform=fig.transFigure,
                               boxstyle="round,pad=0,rounding_size=0.007", facecolor=T["tarjeta"],
                               edgecolor=(0, 0, 0, 0.06), lw=1, zorder=1)
            fig.patches.append(p)
            self.cards[key] = p
            self.card_titles[key] = fig.text((a + 26) / 1920, 1 - (b + 18) / 1080, nombres[key].upper(), fontsize=11,
                                             weight="semibold", color=T["tinta3"], va="top", zorder=3)
        a, b, w, h = CARDS["teoria"]
        self.eq = fig.text((a + 26) / 1920, 1 - (b + 82) / 1080, "", fontsize=21, color=T["tinta"], va="center",
                           zorder=3)
        self.teo = [fig.text((a + 26) / 1920, 1 - (b + 150 + 30 * j) / 1080, "", fontsize=13.5, color=T["tinta2"],
                             va="top", zorder=3) for j in range(3)]
        a, b, w, h = CARDS["filtros"]
        self.fil_txt = fig.text((a + 26) / 1920, 1 - (b + 42) / 1080, F["tarjetas"][3], fontsize=11.5,
                                color=T["tinta2"], va="top", zorder=3)
        self.fil_txt2 = fig.text((FASORES[0] + FASORES[2] + 30) / 1920, 1 - (FASORES[1] + FASORES[3] - 14) / 1080,
                                 F["tarjetas"][4], fontsize=11, color=T["tinta3"], va="top", zorder=3)
        self.axf = fig.add_axes(px(*FASORES), zorder=3)
        self.axf.axis("off")
        a, b, w, h = CARDS["resultado"]
        self.res = [fig.text((a + 26) / 1920, 1 - (b + 50 + 30 * j) / 1080, "", fontsize=(17 if j == 0 else 13),
                             weight=("semibold" if j == 0 else "normal"), color=(T["tinta"] if j == 0 else T["tinta2"]),
                             va="top", zorder=3) for j in range(5)]
        # barra de excursión (escala logarítmica, con Xmax)
        self.axe = fig.add_axes(px(*EXC), zorder=3)
        self.axe.set_xscale("log")
        self.axe.set_xlim(1e-3, 1e2)
        self.axe.set_ylim(0, 1)
        self.axe.set_yticks([])
        self.axe.set_facecolor("#eceeef")
        for s in self.axe.spines.values():
            s.set_visible(False)
        self.axe.tick_params(labelsize=9, colors=T["tinta2"], length=2, pad=2)
        # Xmax se rotula como una marca más del eje, en ámbar, para que no choque con las cifras
        self.axe.set_xticks([1e-3, 1e-2, 1e-1, D.xmax_mm, 10, 100])
        self.axe.set_xticklabels(["0,001" if lang == "es" else "0.001", "0,01" if lang == "es" else "0.01",
                                  "0,1" if lang == "es" else "0.1", F["excursion"][1], "10", "100 mm"])
        self.axe.get_xticklabels()[3].set_color(T["acento"])
        self.bar = Rectangle((1e-3, 0), 0, 1, color=T["tinta2"])
        self.axe.add_patch(self.bar)
        self.axe.axvline(D.xmax_mm, color=T["acento"], lw=2)
        self.exc_t = fig.text(EXC[0] / 1920, 1 - (EXC[1] - 22) / 1080, "", fontsize=11.5, color=T["tinta2"],
                              va="top", zorder=3)
        # leyenda inferior
        lg = F["leyenda"]
        self._barra(40, 1018, 300, CMAP_P, (-CAMPO_LIM, CAMPO_LIM), [-2, 0, 2], ["−2", "0", "+2"], lg[0])
        self._barra(660, 1018, 300, CMAP_DB, (DB_MIN, DB_MAX), [-30, -20, -10, 0], ["−30", "−20", "−10", "0 dB"], lg[1])
        for j, s in enumerate((lg[2], lg[3], lg[4])):
            fig.text(1290 / 1920, 1 - (1000 + 22 * j) / 1080, s, fontsize=11, color=T["tinta3"], va="top")
        # título del gancho y cierre
        self.t_big = fig.text(1230 / 1920, 1 - 380 / 1080, "", fontsize=34, weight="bold", color=T["tinta"], va="top",
                              linespacing=1.15, zorder=50)
        self.t_sub = fig.text(1232 / 1920, 1 - 535 / 1080, "", fontsize=18, color=T["tinta2"], va="top", zorder=50)
        self.fin_t = fig.text(70 / 1920, 1 - 250 / 1080, "", fontsize=30, weight="bold", color=T["tinta"], va="top",
                              zorder=50)
        self.fin = [fig.text(70 / 1920, 1 - (320 + 52 * j) / 1080, "", fontsize=19, color=T["tinta"], va="top",
                             zorder=50) for j in range(5)]
        self.velo_d = self._velo(px(1280, 140, 620, 845), 40)
        self.velo = self._velo([0, 0, 1, 1], 60)
        self.dibujados = {}

    def _velo(self, rect, z):
        ax = self.fig.add_axes(rect, zorder=z)
        ax.axis("off")
        im = ax.imshow(np.zeros((2, 2, 4)), extent=[0, 1, 0, 1], aspect="auto")
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        return im

    def _set_velo(self, im, a):
        im.set_data(np.broadcast_to(np.r_[np.array(to_rgb(T["fondo"])), a], (2, 2, 4)).copy())

    def _barra(self, x, y, w, cmap, lim, ticks, labels, titulo):
        cax = self.fig.add_axes(px(x, y, w, 10))
        cb = self.fig.colorbar(plt.cm.ScalarMappable(cmap=cmap, norm=plt.Normalize(*lim)), cax=cax,
                               orientation="horizontal")
        cb.outline.set_visible(False)
        cb.set_ticks(ticks)
        cb.set_ticklabels(labels)
        cax.tick_params(labelsize=9.5, colors=T["tinta2"], length=2, pad=2)
        self.fig.text(x / 1920, 1 - (y - 22) / 1080, titulo, fontsize=11, color=T["tinta2"], va="top")

    def _fasores(self, c, trasera=False):
        ax = self.axf
        ax.clear()
        ax.axis("off")
        est = c["est"]
        D = self.D
        q = est.extra["q"]  # filtro publicado (sin las ganancias de las unidades)
        # misma orientación que la escena 3D: de frente, φ > 0 (−x) a la derecha; desde detrás, a la izquierda
        xs = est.pos[:, 0] if trasera else -est.pos[:, 0]
        zs = est.pos[:, 2]
        d = D.cfg["matriz"]["separacion_m"]
        lim = max(np.abs(xs).max(), np.abs(zs).max()) + d / 2
        ax.set_xlim(-lim, lim)
        ax.set_ylim(-lim, lim)
        ax.set_aspect("equal")
        cols = CMAP_P((np.clip(c["vel"], -1, 1) + 1) / 2)
        for x, z, col in zip(xs, zs, cols):
            ax.add_patch(Rectangle((x - 0.46 * d, z - 0.46 * d), 0.92 * d, 0.92 * d, color=col, lw=0))
        a = np.abs(q) / np.abs(q).max() * 0.42 * d
        ang = np.angle(q)
        ax.quiver(xs, zs, a * np.cos(ang), a * np.sin(ang), angles="xy", scale_units="xy", scale=1,
                  color=T["tinta"], width=0.012, headwidth=3.2, headlength=3.4, headaxislength=3.0)
        self.dibujados["fasores"] = dict(trasera=trasera, x=xs.tolist(), z=zs.tolist(), u=(a * np.cos(ang)).tolist(),
                                         v=(a * np.sin(ang)).tolist())

    def _rotulo(self, it, ct, sub2=""):
        a = ease((it.t_cap) / 0.5)
        x, y = 64 + (1 - a) * 30, 166
        num = it.cap.numero
        has = bool(num)
        vis = it.cap.cid not in ("gancho", "resumen")
        for o in (self.r_num, self.r_tit, self.r_sub, self.r_sub2):
            o.set_visible(vis)
        if not vis:
            return
        self.r_num.set_visible(has)
        self.r_num.set_position(((x + 18) / 1920, 1 - (y + 1) / 1080))
        self.r_num.set_text(num)
        self.r_num.set_alpha(a)
        self.r_num.get_bbox_patch().set_alpha(a)
        xt = x + (50 if has else 0)
        self.r_tit.set_position((xt / 1920, 1 - y / 1080))
        self.r_tit.set_text(ct["titulo"])
        self.r_tit.set_alpha(a)
        b = ease(it.t_paso / 0.45)
        self.r_sub.set_position(((xt + (1 - b) * 16) / 1920, 1 - (y + 36) / 1080))
        self.r_sub.set_text(ct["sub"])
        self.r_sub.set_alpha(min(a, b))
        self.r_sub2.set_position((xt / 1920, 1 - (y + 62) / 1080))
        self.r_sub2.set_text(sub2)
        self.r_sub2.set_alpha(min(a, b))

    def dibujar(self, img3d, it, c):
        D, lang = self.D, self.lang
        cid = it.cap.cid
        self.im3.set_data(img3d)
        ct = tx.capitulo(D, lang, cid, it.paso)
        tray = cid in ("direccion", "gancho", "resumen")
        ctr = tx.cuadro_tray(D, c["est"].extra["k"], lang) if (tray and c is not None) else None
        self._rotulo(it, ct, ctr["tramo"] if (cid == "direccion" and ctr) else "")
        derecha = cid not in ("gancho", "resumen")
        for key in self.cards:
            on = derecha and not (key == "filtros" and (cid == "problema" or c is None))
            self.cards[key].set_visible(on)
            self.card_titles[key].set_visible(on)
        self.eq.set_text(ct["ecuacion"] if derecha else "")
        for j, o in enumerate(self.teo):
            o.set_text(ct["teoria"][j] if derecha and j < len(ct["teoria"]) else "")
        fil = derecha and c is not None and cid != "problema"
        for o in (self.axf, self.fil_txt, self.fil_txt2):
            o.set_visible(fil)
        if fil:
            trasera = gu.vista_trasera(it.t)
            self.fil_txt2.set_text(self.F["tarjetas"][5 if trasera else 4])
            self._fasores(c, trasera)
        if cid == "direccion" and ctr:
            lineas = [ctr["contraste"], ctr["rango"], ctr["pedida"], ctr["maximo"], ctr["dif"]]
        else:
            lineas = ct["resultado"]
        for j, o in enumerate(self.res):
            o.set_text(lineas[j] if derecha and j < len(lineas) else "")
            o.set_fontsize(17 if (j == 0 and cid != "problema") else 13)
            o.set_weight("semibold" if (j == 0 and cid != "problema") else "normal")
        ex = tx.excursion(D, cid, it.paso) if derecha else None
        for o in (self.axe, self.exc_t):
            o.set_visible(ex is not None)
        if ex is not None:
            self.bar.set_width(max(ex[1], 1e-3) - 1e-3)
            col = "#b3261e" if ex[1] > D.xmax_mm else T["tinta2"]
            self.bar.set_color(col)
            self.exc_t.set_text(f"{self.F['excursion'][0]}: {tx.num(ex[1], 3 if ex[1] < 0.1 else 2, lang)} mm")
        # título (gancho) y cierre
        a_t = (1 - ease((it.t_cap - (it.cap.duracion - 0.8)) / 0.8)) if cid == "gancho" else 0.0
        self.t_big.set_text(self.F["titulo"][0] if a_t > 0 else "")
        self.t_big.set_alpha(a_t)
        self.t_sub.set_text(self.F["titulo"][1] if a_t > 0 else "")
        self.t_sub.set_alpha(a_t)
        a_f = ease(it.t_cap / 0.8) if cid == "resumen" else 0.0
        self.fin_t.set_text(self.F["cierre"][0] if a_f > 0 else "")
        self.fin_t.set_alpha(a_f)
        for j, o in enumerate(self.fin):
            o.set_text(self.F["cierre"][1 + j] if a_f > 0 else "")
            o.set_alpha(a_f)
        # velos: cambio de paso (0,35 s), cierre, entrada/salida del video
        dt = it.t - it.inicio_paso
        dip = 0.55 * max(0.0, 1 - abs(dt - 0.0) / 0.35) if it.inicio_paso > 0 else 0.0
        self._set_velo(self.velo3, max(dip, 0.88 * a_f))
        a_cards = 1.0 if derecha else 0.0
        if cid == "problema":
            a_cards = ease(it.t_cap / 0.8)
        self._set_velo(self.velo_d, 1 - a_cards)
        self._set_velo(self.velo, max(0.0, 1 - it.t / 0.6, 1 - (gu.DURACION - it.t) / 0.6))
        self.dibujados.update(rotulo=[self.r_num.get_text() if self.r_num.get_visible() else "",
                                      self.r_tit.get_text() if self.r_tit.get_visible() else "",
                                      self.r_sub.get_text() if self.r_sub.get_visible() else "",
                                      self.r_sub2.get_text() if self.r_sub2.get_visible() else ""],
                              ecuacion=self.eq.get_text(), teoria=[o.get_text() for o in self.teo],
                              resultado=[o.get_text() for o in self.res],
                              excursion=self.exc_t.get_text() if ex is not None else "")
        self.fig.canvas.draw()
        return np.asarray(self.fig.canvas.buffer_rgba())[..., :3].copy()


# ----------------------------------------------------------------------------------------------- un cuadro
class Render:
    def __init__(self, D: Datos, langs=("es",), res=1080):
        self.D = D
        k = res / 1080
        x0, y0, x1, y1 = VIEW
        self.e3 = Escena3D(D, (int((x1 - x0) * k), int((y1 - y0) * k)))
        self.L = {lang: Lienzo(D, lang, res) for lang in langs}

    def cuadro(self, t):
        D = self.D
        it = gu.instante(t)
        est = gu.estado(D, it)
        c = D.fis.campo(est, t) if est is not None else None
        img = self.e3.render(c, camara(D, t), visibilidad(D, it, c))
        return {lang: L.dibujar(img, it, c) for lang, L in self.L.items()}, it, c


def tiempos():
    return np.arange(int(round(gu.DURACION * FPS))) / FPS


# ----------------------------------------------------------------------------------------------- manifiesto
def manifiesto(D, lang):
    caps = []
    for c in gu.CAPITULOS:
        caps.append({"cid": c.cid, "inicio_s": gu.inicio(c.cid), "duracion_s": c.duracion, "pasos_s": list(c.pasos),
                     "textos": [tx.capitulo(D, lang, c.cid, j) for j in range(len(c.pasos))],
                     "excursion": [tx.excursion(D, c.cid, j) for j in range(len(c.pasos))]})
    return {"idioma": lang, "fijos": tx.fijos(D, lang), "capitulos": caps,
            "trayectoria": [tx.cuadro_tray(D, k, lang) for k in range(D.n)],
            "video": {"duracion_s": gu.DURACION, "fps": FPS, "fotogramas": {k: t_fotograma(k) for k in FOTOGRAMAS}},
            "escalas": {"db": [DB_MIN, DB_MAX], "campo_lim": CAMPO_LIM}}


def storyboard(D):
    L = ["# Storyboard: dirigir el sonido con una matriz 8 × 8", "",
         "Generado por `python -m electroacoustic_simulator.animacion.matriz.render --storyboard`. Cifras de "
         "`results/matriz_capitulos/` y `results/matriz_8x8/` de AcousticBeamforming.", "",
         "| Tiempo (s) | Capítulo | Paso | Ecuación | Resultado | Cámara (acimut, elevación) |", "|---|---|---|---|---|---|"]
    for c in gu.CAPITULOS:
        t0 = gu.inicio(c.cid)
        a = 0.0
        for j, d in enumerate(c.pasos):
            ct = tx.capitulo(D, "es", c.cid, j)
            titulo = ct["titulo"] or {"gancho": "Gancho", "resumen": "Resumen"}.get(c.cid, c.cid)
            L.append(f"| {tx.num(t0 + a, 1)}–{tx.num(t0 + a + d, 1)} | {c.numero} {titulo} | {ct['sub'] or '—'} | "
                     f"{ct['ecuacion'] or '—'} | {'; '.join(ct['resultado']) or '—'} | "
                     f"{_cam_txt(t0 + a, t0 + a + d)} |")
            a += d
    L += ["", "Escena 3D a escala real: semiplanos de presión instantánea (CET-D9) que contienen el eje del haz y "
          "cúpula de nivel a 3 m (CET-L17), vista por dentro. Panel derecho: teoría, filtros (fasores de q, color = "
          "velocidad del cono) y resultado con la excursión frente a Xmax.", "",
          "Cámara: acimut desde +y hacia +x. La cúpula muestra solo su mitad lejana (vista por dentro), así que todo el "
          "video mira desde detrás de la matriz (acimut > 90°): la dirección pedida y el lóbulo de rejilla caen en esa "
          "mitad. Desde detrás, φ > 0 queda a la izquierda; el panel de filtros se dibuja con la misma orientación y "
          "lo rotula («vista desde detrás · ← φ +»). En el capítulo 7 se muestra el plano que contiene el movimiento "
          "del haz en cada tramo y se apaga el que quedaría de canto.", ""]
    return "\n".join(L) + "\n"


def _cam_txt(t0, t1):
    a0, e0 = gu.camara_angulos(t0 + 1e-3)
    a1, e1 = gu.camara_angulos(t1 - 1e-3)
    el = f"{e0:.0f}°" if round(e0) == round(e1) else f"{e0:.0f}→{e1:.0f}°"
    return f"{a0:.0f}→{a1:.0f}°, {el}"


# ----------------------------------------------------------------------------------------------- ejecución
def video(D, langs, res, salidas, n0, n1):
    R = Render(D, langs, res)
    w, h = (1920, 1080) if res == 1080 else (1280, 720)
    prs = {}
    for lang in langs:
        cmd = ["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r",
               str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p",
               "-movflags", "+faststart", str(salidas[lang])]
        prs[lang] = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    ts = tiempos()
    t_ini = time.time()
    for i in range(n0, n1):
        imgs, _, _ = R.cuadro(ts[i])
        for lang in langs:
            prs[lang].stdin.write(np.ascontiguousarray(imgs[lang][:h, :w]).tobytes())
        if (i - n0) % 60 == 0:
            print(f"[{n0}] {i - n0}/{n1 - n0}  {(time.time() - t_ini) / max(i - n0, 1):.2f} s/cuadro", flush=True)
    for p in prs.values():
        p.stdin.close()
        p.wait()


def sufijo(lang):
    return "" if lang == "es" else f"_{lang}"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--res", type=int, default=1080, choices=[720, 1080])
    ap.add_argument("--idioma", default="ambos", choices=["es", "en", "ambos"])
    ap.add_argument("--storyboard", action="store_true")
    ap.add_argument("--solo-fotogramas", action="store_true")
    ap.add_argument("--revision", action="store_true", help="solo los 5 fotogramas de revisión")
    ap.add_argument("--instantes", default="")
    ap.add_argument("--trabajos", type=int, default=4)
    ap.add_argument("--segmento", default="")
    ap.add_argument("--cache", default="")
    a = ap.parse_args(argv)
    langs = ("es", "en") if a.idioma == "ambos" else (a.idioma,)
    D = Datos()
    n_tot = len(tiempos())
    if a.segmento:
        i, n = map(int, a.segmento.split("/"))
        cortes = np.round(np.linspace(0, n_tot, n + 1)).astype(int)
        cache = Path(a.cache)
        video(D, langs, a.res, {lang: cache / f"parte{sufijo(lang)}_{i:02d}.mp4" for lang in langs},
              cortes[i], cortes[i + 1])
        return
    OUT.mkdir(parents=True, exist_ok=True)
    for lang in langs:
        (OUT / f"textos{sufijo(lang)}.json").write_text(json.dumps(manifiesto(D, lang), ensure_ascii=False, indent=1)
                                                        + "\n", encoding="utf-8")
    (OUT / "storyboard.md").write_text(storyboard(D), encoding="utf-8")
    if a.storyboard:
        return
    R = Render(D, langs, 1080)
    if a.instantes:
        d = OUT / "revision"
        d.mkdir(exist_ok=True)
        for s in a.instantes.split(","):
            imgs, _, _ = R.cuadro(round(float(s) * FPS) / FPS)
            for lang in langs:
                p = d / f"t{float(s):06.2f}{sufijo(lang)}.png"
                Image.fromarray(imgs[lang]).save(p)
                print(p, flush=True)
        return
    nombres = REVISION if a.revision else tuple(FOTOGRAMAS)
    for lang in langs:
        (OUT / f"fotogramas{sufijo(lang)}").mkdir(exist_ok=True)
    for nombre in nombres:
        imgs, _, _ = R.cuadro(t_fotograma(nombre))
        for lang in langs:
            p = OUT / f"fotogramas{sufijo(lang)}" / f"{nombre}.png"
            Image.fromarray(imgs[lang]).save(p, optimize=True)
            print(p, flush=True)
    del R
    if a.revision or a.solo_fotogramas:
        return
    cache = OUT / "_cache"
    cache.mkdir(exist_ok=True)
    n = max(a.trabajos, 1)
    procs = [subprocess.Popen([sys.executable, "-m", "electroacoustic_simulator.animacion.matriz.render", "--res",
                               str(a.res), "--idioma", a.idioma, "--segmento", f"{i}/{n}", "--cache", str(cache)])
             for i in range(n)]
    if any(p.wait() for p in procs):
        raise SystemExit("falló un segmento del video")
    for lang in langs:
        lista = cache / f"partes{sufijo(lang)}.txt"
        lista.write_text("".join(f"file 'parte{sufijo(lang)}_{i:02d}.mp4'\n" for i in range(n)), encoding="utf-8")
        mp4 = OUT / f"haz_matriz{sufijo(lang)}.mp4"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lista), "-c",
                        "copy", "-movflags", "+faststart", str(mp4)], check=True)
        print(mp4)


if __name__ == "__main__":
    main()
