"""Respuesta de un altavoz: impedancia eléctrica, presión en el eje, excursión y potencia.

Delegado en ``acoustic_source_modeling.models.source.LoudspeakerSystem`` (modelo de parámetros
concentrados, pantalla infinita, radiación de pistón exacta en ambas caras). Opcionalmente, un
tubo (Zwikker–Kosten o sin pérdidas) en la cara delantera con terminación sin pestaña.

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
class LoudspeakerResult:
    f: NDArray[np.float64]
    ze: NDArray[np.complex128]
    spl_axis: NDArray[np.float64]  # dB re 20 µPa a r, fasor RMS
    excursion_peak: NDArray[np.float64]  # m
    acoustic_power: NDArray[np.float64]  # W
    vg: float
    r: float
    notes: tuple[str, ...]


def simulate(speaker: Loudspeaker, f, vg: float = 2.83, r: float = 1.0, t_celsius: float = 20.0,
             tube: TubeSpec | None = None) -> LoudspeakerResult:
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
    if r < 10 * a:
        notes.append(f"r = {r} m no está en campo lejano del pistón (a = {a * 1000:.0f} mm)")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        res = LoudspeakerSystem(speaker.ts, speaker.coil, air, **kwargs).solve(f, vg=vg, r=r)
    if speaker.xmax_m is not None and np.any(res.excursion_peak > speaker.xmax_m):
        notes.append(f"la excursión supera Xmax = {speaker.xmax_m * 1000:.1f} mm: el modelo lineal no vale ahí")
    return LoudspeakerResult(f, res.ze, res.spl_axis(), res.excursion_peak, res.acoustic_power, vg, r, tuple(notes))


def log_frequencies(fmin: float = 10.0, fmax: float = 20000.0, n: int = 400) -> NDArray[np.float64]:
    return np.geomspace(fmin, fmax, n)
