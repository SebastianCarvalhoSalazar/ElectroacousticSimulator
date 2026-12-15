"""Respuesta de un altavoz: impedancia eléctrica, presión en el eje, excursión y potencia.

Delegado en ``acoustic_source_modeling.models.source.LoudspeakerSystem`` (modelo de parámetros
concentrados, pantalla infinita, radiación de pistón exacta en ambas caras). Opcionalmente, un
tubo (Zwikker–Kosten o sin pérdidas) en la cara delantera con terminación sin pestaña, y una caja
cerrada en la cara trasera (``ClosedBox`` de AcousticSourceModeling, Beranek & Mellow 2012, cap. 7,
ec. 7.12–7.15): entonces solo radia la cara delantera.

La caja necesita ``acoustic_source_modeling.physics.enclosure``. Si la versión instalada de
AcousticSourceModeling no lo trae, :data:`HAS_ENCLOSURE` es ``False`` y la opción no está disponible.

Validez (ver AcousticSourceModeling, docs/fisica.md): excursión pequeña frente a Xmax, por
debajo de la ruptura modal del diafragma; presión en el eje solo en campo lejano (r ≫ a, r ≫ ka²)
y con la boca en pantalla; con tubo, onda plana (f < corte del primer modo) y ka < 0,5 en la boca.
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from acoustic_source_modeling.models.source import LoudspeakerSystem
from acoustic_source_modeling.models.waveguide import LosslessTube, ZwikkerKostenTube, plane_wave_cutoff
from acoustic_source_modeling.physics.air import AirProperties
from acoustic_source_modeling.physics.radiation import BaffledPiston, UnflangedLowKa

from .presets import Loudspeaker

try:
    from acoustic_source_modeling.physics.enclosure import (
        ClosedBox,
        Lining,
        equivalent_alignment,
        ripple_db,
    )
    HAS_ENCLOSURE = True
except ImportError:  # AcousticSourceModeling sin el módulo de caja cerrada
    HAS_ENCLOSURE = False

LINING_THICKNESS_M = 0.0125  # Beranek & Mellow (2012), §7.6: forro sugerido para cajas de menos de 0,5 m
LINING_RFD_Z0 = 3.0  # Rf·d = 3ρ0c, el valor de la Fig. 7.12 del libro (no es un material medido)

TUBES = {"zwikker_kosten": ZwikkerKostenTube, "sin_perdidas": LosslessTube}


@dataclass(frozen=True)
class TubeSpec:
    length: float  # m
    radius: float  # m
    model: str = "zwikker_kosten"

    def build(self):
        if self.model not in TUBES:
            raise ValueError(f"modelo de tubo desconocido: {self.model}")
        if self.length <= 0 or self.radius <= 0:
            raise ValueError("longitud y radio deben ser positivos")
        return TUBES[self.model](self.radius, self.length)


@dataclass(frozen=True)
class BoxSpec:
    """Caja cerrada rectangular en la cara trasera, una por altavoz.

    ``width`` × ``height``: lados interiores de la pared frontal [m]; ``depth``: profundidad interior total [m].
    Con ``lining``, la pared trasera lleva el forro del libro (12,5 mm, Rf·d = 3ρ0c) y el aire ocupa
    ``depth − 12,5 mm``. Mismo criterio que ``experiments/caja_cerrada.py`` de AcousticSourceModeling.
    """

    width: float
    height: float
    depth: float
    lining: bool = True

    def air_depth(self) -> float:
        return self.depth - (LINING_THICKNESS_M if self.lining else 0.0)

    def build(self, air: AirProperties):
        if not HAS_ENCLOSURE:
            raise RuntimeError("la versión instalada de AcousticSourceModeling no trae la caja cerrada")
        if min(self.width, self.height, self.depth) <= 0:
            raise ValueError("dimensiones positivas")
        if self.air_depth() <= 0:
            raise ValueError("la profundidad debe superar el espesor del forro (12,5 mm)")
        lining = Lining(LINING_THICKNESS_M, LINING_RFD_Z0 * air.z0) if self.lining else None
        return ClosedBox(self.width, self.height, self.air_depth(), lining=lining)


@dataclass(frozen=True)
class BoxInfo:
    """Datos de la caja y de la alineación (sin tubo). ``fc``, ``qtc`` y ``ripple_db`` son ``None`` con tubo."""

    air_volume_l: float
    first_axial_mode_hz: float  # c/(2·l_aire)
    fc: float | None
    qtc: float | None
    ripple_db: float | None


@dataclass(frozen=True)
class LoudspeakerResult:
    f: NDArray[np.float64]
    ze: NDArray[np.complex128]
    spl_axis: NDArray[np.float64]  # dB re 20 µPa a r, fasor RMS
    excursion_peak: NDArray[np.float64]  # m
    acoustic_power: NDArray[np.float64]  # W
    vg: float
    r: float
    notes: tuple[str, ...]
    box: BoxInfo | None = None


def simulate(speaker: Loudspeaker, f, vg: float = 2.83, r: float = 1.0, t_celsius: float = 20.0,
             tube: TubeSpec | None = None, box: BoxSpec | None = None) -> LoudspeakerResult:
    f = np.asarray(f, dtype=float)
    if np.any(f <= 0):
        raise ValueError("frecuencias positivas")
    air = AirProperties.from_temperature(t_celsius)
    notes = []
    kwargs = {}
    if tube is not None:
        kwargs = {"waveguide": tube.build(), "termination": UnflangedLowKa(warn=False)}
        fc = plane_wave_cutoff(tube.radius, air.c)
        ka_half = 0.5 * air.c / (2 * np.pi * tube.radius)
        if f.max() > ka_half:
            notes.append(f"terminación sin pestaña fuera de rango sobre ka = 0,5 ({ka_half:.0f} Hz)")
        if f.max() > fc:
            notes.append(f"sobre {fc:.0f} Hz se propagan modos superiores: el modelo de onda plana no vale")
        notes.append("transición diafragma–tubo abrupta (continuidad de velocidad volumétrica); "
                     "con tubo, la presión en el eje supone la boca en pantalla")
    else:
        kwargs = {"termination": BaffledPiston()}
    a = speaker.ts.radius
    info = None
    if box is not None:
        rear = box.build(air)
        if np.sqrt(np.pi) * a > min(box.width, box.height):
            raise ValueError(f"el pistón equivalente ({np.sqrt(np.pi) * a * 1000:.0f} mm de lado) no cabe en la "
                             "pared frontal de la caja")
        kwargs["rear"] = rear
        f_axial = air.c / (2 * box.air_depth())
        fc = qtc = rip = None
        if tube is None:
            ts = speaker.ts
            mmd = ts.mms - 2 * 8 * air.rho * a**3 / 3  # el ajuste en aire libre incluye la masa de aire de dos caras
            al = equivalent_alignment(ts.re, ts.bl, mmd, ts.cms, ts.rms, ts.sd, rear, BaffledPiston(), air)
            fc, qtc, rip = al.fc, al.qtc, ripple_db(al.qtc)
        info = BoxInfo(1000 * rear.air_volume, f_axial, fc, qtc, rip)
        if f.max() > f_axial:
            notes.append(f"el primer modo axial de la caja ({f_axial:.0f} Hz) cae en la banda"
                         + ("; el forro lo amortigua solo en parte" if box.lining else " y la caja no tiene forro"))
    if r < 10 * a:
        notes.append(f"r = {r} m no está en campo lejano del pistón (a = {a * 1000:.0f} mm)")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        res = LoudspeakerSystem(speaker.ts, speaker.coil, air, **kwargs).solve(f, vg=vg, r=r)
    if speaker.xmax_m is not None and np.any(res.excursion_peak > speaker.xmax_m):
        notes.append(f"la excursión supera Xmax = {speaker.xmax_m * 1000:.1f} mm: el modelo lineal no vale ahí")
    return LoudspeakerResult(f, res.ze, res.spl_axis(), res.excursion_peak, res.acoustic_power, vg, r, tuple(notes),
                             info)


def log_frequencies(fmin: float = 10.0, fmax: float = 20000.0, n: int = 400) -> NDArray[np.float64]:
    return np.geomspace(fmin, fmax, n)
