"""Guion del video: capítulos, pasos, qué estado físico se dibuja y con qué cámara.

Cada paso de un capítulo usa un juego de filtros publicado (``datos.Datos.estado_caso``) o un cuadro de la
trayectoria (``datos.Datos.estado_tray``: un diseño robusto por cuadro, sin interpolar). Al cambiar de paso cambian
los filtros de golpe (otro régimen estacionario); la escena 3D se vela 0,35 s para marcarlo.

Ritmo: algo nuevo cada 2–3 s (frases de «Qué está pasando» en ``textos.que_pasa`` y cifras del resultado).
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
    Capitulo("gancho", "", 6.0, (6.0,), (134, 142, 10), (False, True)),
    Capitulo("problema", "1", 6.0, (6.0,), (150, 158, 26), (False, False)),
    Capitulo("piston", "2", 6.0, (6.0,), (150, 158, 22), (True, True)),
    Capitulo("superposicion", "3", 10.0, (5.0, 5.0), (160, 152, 22), (True, False)),
    Capitulo("limites", "4", 10.5, (3.5, 3.5, 3.5), (176, 184, 52), (True, False)),
    Capitulo("reales", "5", 10.0, (2.5, 7.5), (150, 158, 26), (True, False)),
    Capitulo("robusto", "6", 6.0, (6.0,), (156, 162, 26), (True, False)),
    Capitulo("direccion", "7", 31.5, (31.5,), (176, 170, 16), (True, True)),
    Capitulo("resumen", "", 6.0, (6.0,), (170, 172, 16), (True, False)),
)
# apertura: el círculo publicado (trayectoria de matriz_8x8.json, tramo «Círculo», radio 35°), desde K_GANCHO
K_GANCHO = 780
# capítulo 7: cuadros K_DIRECCION … K_DIRECCION + 31,5 s de la trayectoria (sin los tramos quietos al frente)
K_DIRECCION = 45
# sección 5: las unidades pasan de idénticas a reales una a una durante T_CAMBIO s al empezar el paso 1
T_CAMBIO = 2.5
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


def k_tray(D, it: Instante):
    """Cuadro de la trayectoria publicada que se dibuja (apertura, capítulo 7 y resumen); None en los demás."""
    cid = it.cap.cid
    if cid == "gancho":
        return min(D.n - 1, K_GANCHO + int(round(it.t_cap * D.fps)))
    if cid == "direccion":
        return min(D.n - 1, K_DIRECCION + int(round(it.t_cap * D.fps)))
    if cid == "resumen":
        return D.n - 1
    return None


def n_reales(D, it: Instante) -> int:
    """Unidades reales (no idénticas) en la sección 5: 0 en el paso 0; de 0 a 64 en los primeros T_CAMBIO s del
    paso 1."""
    if it.cap.cid != "reales" or it.paso == 0:
        return 0
    n = len(D.pos)
    return int(np.clip(np.ceil(n * it.t_paso / T_CAMBIO), 0, n))


def estado(D, it: Instante):
    """Estado físico del instante (None en «problema»: la matriz está en silencio)."""
    cid, p = it.cap.cid, it.paso
    k = k_tray(D, it)
    if k is not None:
        return D.estado_tray(k)
    if cid == "problema":
        return None
    if cid == "piston":
        return D.estado_caso("piston")
    if cid == "superposicion":
        return D.estado_caso(("en_fase", "retardo_suma")[p])
    if cid == "limites":
        return D.estado_caso(f"robusto_{D.cfg_cap['frecuencias_Hz'][p]:g}")
    if cid == "reales":
        return D.estado_caso("sin_robustez", n_reales=n_reales(D, it))
    if cid == "robusto":
        return D.estado_caso("robusto_1000")
    raise KeyError(cid)


def estela(D, it: Instante, n=36):
    """Direcciones pedidas de los últimos ``n`` cuadros (estela en la cúpula), en la apertura y el capítulo 7."""
    k = k_tray(D, it)
    if k is None or it.cap.cid == "resumen":
        return None
    k0 = K_GANCHO if it.cap.cid == "gancho" else K_DIRECCION
    ks = np.arange(max(k0, k - n + 1), k + 1)
    from acoustic_beamforming.steering import direction
    return direction(D.r["phi"][ks], D.r["e"][ks])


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
        t_cap = t_cap + K_DIRECCION / 30.0  # las claves están en segundos de la trayectoria (30 fps)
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
