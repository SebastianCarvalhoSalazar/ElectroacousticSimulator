"""Guion del video: capítulos, pasos, qué estado físico se dibuja y con qué cámara.

Cada paso de un capítulo usa un juego de filtros publicado (``datos.Datos.estado_caso``) o un cuadro de la
trayectoria (``datos.Datos.estado_tray``). Al cambiar de paso cambian los filtros de golpe (otro régimen
estacionario); la escena 3D se vela 0,35 s para marcarlo.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Capitulo:
    cid: str
    numero: str  # "" sin rótulo numerado
    duracion: float
    pasos: tuple  # duraciones de los pasos (suman ``duracion``)
    camara: tuple  # (acimut inicial, acimut final, elevación) en grados; acimut > 0 hacia +x
    planos: tuple  # (horizontal, vertical) visibles


CAPITULOS = (
    Capitulo("gancho", "", 6.0, (6.0,), (160, 176, 22), (True, False)),
    Capitulo("problema", "1", 14.0, (14.0,), (150, 160, 26), (False, False)),
    Capitulo("piston", "2", 12.0, (12.0,), (150, 160, 22), (True, True)),
    Capitulo("superposicion", "3", 16.0, (8.0, 8.0), (160, 152, 22), (True, False)),
    Capitulo("limites", "4", 18.0, (6.0, 6.0, 6.0), (176, 184, 52), (True, False)),
    Capitulo("reales", "5", 16.0, (6.0, 10.0), (150, 158, 26), (True, False)),
    Capitulo("robusto", "6", 12.0, (12.0,), (156, 162, 26), (True, False)),
    Capitulo("direccion", "7", 36.0, (36.0,), (176, 170, 16), (True, True)),
    Capitulo("resumen", "", 8.0, (8.0,), (170, 172, 16), (True, False)),
)
DURACION = sum(c.duracion for c in CAPITULOS)


@dataclass(frozen=True)
class Instante:
    t: float
    i_cap: int
    cap: Capitulo
    paso: int
    t_cap: float  # s desde el inicio del capítulo
    t_paso: float  # s desde el inicio del paso
    inicio_paso: float  # instante absoluto del inicio del paso


def instante(t: float) -> Instante:
    t0 = 0.0
    for i, c in enumerate(CAPITULOS):
        if t < t0 + c.duracion or i == len(CAPITULOS) - 1:
            tc = min(t - t0, c.duracion - 1e-9)
            a = 0.0
            for j, d in enumerate(c.pasos):
                if tc < a + d or j == len(c.pasos) - 1:
                    return Instante(t, i, c, j, tc, tc - a, t0 + a)
                a += d
        t0 += c.duracion
    raise AssertionError


def inicio(cid: str) -> float:
    t0 = 0.0
    for c in CAPITULOS:
        if c.cid == cid:
            return t0
        t0 += c.duracion
    raise KeyError(cid)


def estado(D, it: Instante):
    """Estado físico del instante (None en «problema»: la matriz está en silencio)."""
    cid, p = it.cap.cid, it.paso
    if cid == "gancho":  # el barrido horizontal publicado, desde su inicio
        k0 = int(round(D.cfg["trayectoria"][0]["duracion_s"] * D.fps))
        return D.estado_tray(min(D.n - 1, k0 + int(round(it.t_cap * D.fps))))
    if cid == "problema":
        return None
    if cid == "piston":
        return D.estado_caso("piston")
    if cid == "superposicion":
        return D.estado_caso(("en_fase", "retardo_suma")[p])
    if cid == "limites":
        return D.estado_caso(f"robusto_{D.cfg_cap['frecuencias_Hz'][p]:g}")
    if cid == "reales":
        return D.estado_caso("sin_robustez", nominal=(p == 0))
    if cid == "robusto":
        return D.estado_caso("robusto_1000")
    if cid == "direccion":
        return D.estado_tray(min(D.n - 1, int(round(it.t_cap * D.fps))))
    return D.estado_tray(D.n - 1)  # resumen: último cuadro (al frente)


def ease(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


# capítulo 7: la cámara, detrás de la matriz, se ladea durante el barrido vertical para que el plano vertical
# (que contiene z y la dirección pedida) no quede de canto. (segundo del capítulo, acimut, elevación)
# Con la cámara baja, «arriba» en pantalla es e > 0: un punto con e < −elevación aparecería por encima del centro.
CLAVES_DIRECCION = ((0.0, 176, 24), (9.6, 186, 24), (11.4, 142, 22), (16.4, 136, 22), (18.6, 150, 14),
                    (33.0, 166, 14), (36.0, 170, 16))


def _orbita(cap, t_cap):
    if cap.cid == "direccion":
        ts = [c[0] for c in CLAVES_DIRECCION]
        j = int(np.clip(np.searchsorted(ts, t_cap, side="right") - 1, 0, len(ts) - 2))
        (t0, a0, e0), (t1, a1, e1) = CLAVES_DIRECCION[j], CLAVES_DIRECCION[j + 1]
        x = float(np.clip((t_cap - t0) / (t1 - t0), 0, 1))
        s = x * x * (3 - 2 * x)
        return np.array([a0 + (a1 - a0) * s, e0 + (e1 - e0) * s], float)
    a0, a1, el = cap.camara
    return np.array([a0 + (a1 - a0) * t_cap / cap.duracion, el], float)


def camara_angulos(t: float):
    """(acimut, elevación) de la cámara: órbita lenta en cada capítulo; al empezar uno, la cámara viaja desde donde
    terminó el anterior (1,2 s, o 3 s si el giro supera 40°).

    Acimut medido desde +y hacia +x. La cúpula muestra solo su mitad lejana, así que todo el video mira desde detrás
    de la matriz (acimut > 90°): así caen en esa mitad la dirección pedida (φ = 0° o 40°, y el barrido del capítulo 7
    en ambos signos de φ y e) y el lóbulo de rejilla a −35,6°. Desde detrás, φ > 0 queda a la izquierda."""
    it = instante(float(np.clip(t, 0, DURACION - 1e-6)))
    actual = _orbita(it.cap, it.t_cap)
    if it.i_cap == 0:
        return actual
    previo = CAPITULOS[it.i_cap - 1]
    fin = _orbita(previo, previo.duracion)
    tr = 3.0 if abs(actual[0] - fin[0]) > 40 else 1.2
    if it.t_cap >= tr:
        return actual
    x = it.t_cap / tr
    s = x * x * (3 - 2 * x)
    return fin + (actual - fin) * s


def vista_trasera(t: float) -> bool:
    """La cámara está detrás del plano de la pantalla (y < 0)."""
    return bool(np.cos(np.deg2rad(camara_angulos(t)[0])) < 0)
