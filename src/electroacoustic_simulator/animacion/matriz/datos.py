"""Datos y física de la animación de la matriz 8 × 8: todo sale de lo publicado en AcousticBeamforming.

Se leen, al ejecutarse, desde la raíz del repositorio AcousticBeamforming (instalación editable):

- ``examples/matriz_8x8.json``: geometría, frecuencia, distancia, zonas, trayectoria (con los nombres de tramo);
- ``results/matriz_8x8/direcciones.npz``: filtros q por cuadro (m³/s), contraste de los 80 arreglos de evaluación,
  dirección del máximo simulado y nivel de la zona brillante del arreglo dibujado;
- ``results/matriz_8x8/resumen.json``: cifras del recorrido completo y SHA-256 del banco;
- el banco ``pc68_sigma_bl_306_n64.npz``: ganancias g = U/U_nominal del arreglo dibujado, radio del pistón,
  aire y σ de Thiele–Small.

La velocidad de volumen de cada unidad es U = g·q. Los campos se calculan con ``propagation.baffled_piston``
(pistón en pantalla infinita, campo lejano de cada pistón, sin acoplamiento mutuo). No se interpola ningún filtro:
cada cuadro usa los q publicados para su instante (régimen estacionario de esa dirección).

Convención de ángulos (la de ``acoustic_beamforming.steering``): φ > 0 hacia la derecha de quien mira la matriz de
frente (−x del modelo), e > 0 hacia arriba. Todas las vistas se dibujan desde el frente.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

import acoustic_beamforming
import numpy as np
from acoustic_beamforming.propagation import baffled_piston
from acoustic_beamforming.sources import load_source_bank
from acoustic_beamforming.steering import angle_between_deg, direction

ABF_ROOT = Path(acoustic_beamforming.__file__).resolve().parents[2]
CONFIG = ABF_ROOT / "examples" / "matriz_8x8.json"
RESULTADOS = ABF_ROOT / "results" / "matriz_8x8"

O_INI, O_FIN = 4.0, 4.0  # título y cierre (s); usan el primer y el último cuadro publicados (ambos al frente)
CICLO_S = 1.0  # cámara lenta: un ciclo de la frecuencia de diseño dura 1 s de video
R_MIN = 0.15  # no se dibuja el campo a menos de 15 cm de la pantalla (r ≫ a = 2,6 cm)
PMAX = 1.25  # |p|/p_brillante que corresponde al radio máximo del globo
R_GLOBO = 1.5  # radio máximo del globo en la escena (m de la escena, no de la física)
DB_MIN, DB_MAX = -30.0, 3.0  # escala de color del nivel (dB respecto de la zona brillante)
CAMPO_LIM = 2.0  # escala de color de la presión instantánea (× r/R, relativa a la zona brillante)


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


@dataclass(frozen=True)
class Tramo:
    t0: float  # s, en el tiempo de la trayectoria (sin el título)
    t1: float
    numero: str  # "" en los tramos fijos
    titulo: str
    descripcion: str
    seg: dict


def _g(x):
    return f"{x:g}".replace(".", ",").replace("-", "−")


def descripcion(seg: dict) -> str:
    """Descripción breve del tramo, escrita a partir de sus parámetros en la configuración."""
    k = seg["tipo"]
    if k == "fijo":
        return f"φ = {_g(seg['phi'])}°, e = {_g(seg['e'])}°"
    if k == "barrido_phi":
        return f"φ de −{_g(seg['amplitud'])}° a +{_g(seg['amplitud'])}°, e = 0°"
    if k == "barrido_e":
        return f"e de −{_g(seg['amplitud'])}° a +{_g(seg['amplitud'])}°, φ = 0°"
    if k == "diagonales":
        return f"φ hasta ±{_g(seg['amplitud_phi'])}° y e hasta ±{_g(seg['amplitud_e'])}° a la vez"
    if k == "circulo":
        return f"{_g(seg['radio'])}° alrededor del frente"
    raise ValueError(k)


class Datos:
    """Configuración, resultados publicados y matrices de propagación de las vistas."""

    def __init__(self, config: Path = CONFIG, resultados: Path = RESULTADOS):
        self.cfg = cfg = json.loads(Path(config).read_text(encoding="utf-8"))
        self.resumen = json.loads((Path(resultados) / "resumen.json").read_text(encoding="utf-8"))
        npz = np.load(Path(resultados) / "direcciones.npz")
        self.r = {k: npz[k] for k in npz.files}
        self.bank_path = (Path(config).parent / cfg["banco"]).resolve()
        if self.resumen["banco_sha256"] != sha256(self.bank_path):
            raise ValueError("el banco no es el que usaron los resultados publicados (SHA-256 distinto)")
        if self.resumen["configuracion"] != cfg:
            raise ValueError("la configuración no es la de los resultados publicados")
        bank = load_source_bank(self.bank_path)
        self.f = float(cfg["f_Hz"])
        self.i_f = bank.freq_index(self.f)
        self.radius = bank.radius
        air = bank.metadata["air"]
        self.c, self.rho = float(air["c"]), float(air["rho"])
        self.sigma_rel = bank.metadata["sigma_rel"]
        ev0, ev1 = cfg["arreglos_evaluacion"]
        self.n_eval = ev1 - ev0
        self.k_dib = int(cfg["arreglo_dibujado"]) - ev0
        self.g = bank.gains[int(cfg["arreglo_dibujado"]), :, self.i_f]  # ganancias del arreglo dibujado
        self.pos = self.r["posiciones"]
        self.R = float(cfg["distancia_m"])
        self.fps = float(cfg["fps"])
        self.n = len(self.r["t"])
        self.dur = self.n / self.fps  # s de trayectoria
        self.U_all = self.r["q"] * self.g  # [n, 64] velocidad de volumen del arreglo dibujado (m³/s)
        self.umax = float(np.abs(self.U_all).max())
        # tramos
        self.tramos, t0, num = [], 0.0, 0
        for seg in cfg["trayectoria"]:
            fijo = seg["tipo"] == "fijo"
            num += 0 if fijo else 1
            t1 = t0 + float(seg["duracion_s"])
            self.tramos.append(Tramo(t0, t1, "" if fijo else str(num), seg["nombre"], descripcion(seg), seg))
            t0 = t1
        # mapa del hemisferio: la misma rejilla que usó AcousticBeamforming para el máximo simulado
        paso = float(cfg["mapa"]["paso_deg"])
        self.map_phi = np.arange(-90, 90 + 1e-9, paso)
        self.map_e = np.arange(-90, 90 + 1e-9, paso)
        P, E = np.meshgrid(self.map_phi, self.map_e)
        self.map_u = direction(P, E)  # [n_e, n_phi, 3]
        self.H_map = self.H(self.R * self.map_u.reshape(-1, 3))
        # planta (plano horizontal z = 0) y corte vertical a lo largo del acimut pedido
        self.xl = np.linspace(-self.R, self.R, 301)  # lateral, + a la derecha del oyente (= −x del modelo)
        self.yd = np.linspace(0, self.R, 151)
        XL, YD = np.meshgrid(self.xl, self.yd)
        pts = np.stack([-XL.ravel(), YD.ravel(), 0 * XL.ravel()], 1)
        self.rh = np.linalg.norm(pts, axis=1).reshape(XL.shape)
        self.H_h = self.H(pts)
        self.mask_h = (YD < R_MIN) | (self.rh > self.R + 1e-9)
        self.vs = np.linspace(0, self.R, 151)
        self.vz = np.linspace(-2, 2, 201)

    def H(self, receivers):
        return baffled_piston(self.pos, receivers, self.f, self.radius, c=self.c, rho=self.rho)

    # ------------------------------------------------------------------ tiempo del video → cuadro publicado
    @property
    def duracion_video(self) -> float:
        return O_INI + self.dur + O_FIN

    def cuadro(self, t: float) -> int:
        """Índice del cuadro publicado que se muestra en el instante t del video (sin interpolar)."""
        if t < O_INI:
            return 0
        return int(min(self.n - 1, round((t - O_INI) * self.fps)))

    def tramo(self, t: float):
        """Tramo del instante t del video; None en el título y "fin" en el cierre."""
        if t < O_INI:
            return None
        if t >= O_INI + self.dur:
            return "fin"
        return self.tramos[int(self.r["segmento"][self.cuadro(t)])]

    @cached_property
    def trayectoria(self):
        return np.column_stack([self.r["phi"], self.r["e"]])

    # ------------------------------------------------------------------ campos de un cuadro
    def campo(self, t: float, completo: bool = True) -> dict:
        k = self.cuadro(t)
        r = self.r
        phi, e = float(r["phi"][k]), float(r["e"][k])
        u0 = direction(phi, e)
        U = self.U_all[k]
        pb = float(r["p_brillante"][k])
        pmap = (self.H_map @ U).reshape(len(self.map_e), len(self.map_phi))
        c = dict(t=t, k=k, phi=phi, e=e, u0=u0, U=U, pb=pb, pmap=pmap, ac=r["contraste"][k],
                 dbm=20 * np.log10(np.abs(pmap) / pb + 1e-12), pico=(float(r["pico_phi"][k]), float(r["pico_e"][k])),
                 dif=float(r["dif_deg"][k]))
        if completo:
            fase = np.exp(1j * 2 * np.pi * t / CICLO_S)
            ph = (self.H_h @ U).reshape(self.rh.shape) * self.rh / self.R / pb
            c["camp_h"] = np.where(self.mask_h, np.nan, np.real(ph * fase))
            S, Z = np.meshgrid(self.vs, self.vz)
            hd = np.array([-np.sin(np.deg2rad(phi)), np.cos(np.deg2rad(phi)), 0.0])
            pts = S.ravel()[:, None] * hd + np.stack([0 * S.ravel(), 0 * S.ravel(), Z.ravel()], 1)
            rv = np.linalg.norm(pts, axis=1).reshape(S.shape)
            pv_ = (self.H(pts) @ U).reshape(S.shape) * rv / self.R / pb
            c["camp_v"] = np.where((S < R_MIN) | (rv > self.R + 1e-9), np.nan, np.real(pv_ * fase))
            c["vel"] = np.real(U * fase) / self.umax  # velocidad instantánea de cada cono, relativa al máximo
        return c

    def globo(self, c) -> np.ndarray:
        """Superficie del globo: radio lineal en |p|/p_brillante (tope PMAX ↔ R_GLOBO), en las direcciones del mapa."""
        r = R_GLOBO * np.minimum(np.abs(c["pmap"]) / c["pb"], PMAX) / PMAX
        return self.map_u * r[..., None]

    def dif_deg(self, c) -> float:
        return float(angle_between_deg(direction(*c["pico"]), c["u0"]))
