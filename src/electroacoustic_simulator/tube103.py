"""Tubo de 1,03 m excitado por la fuente de Thévenin medida (SAMMI NSU-50N), contra la medición.

Montaje del enunciado del curso (AcousticSourceModeling, docs/auditoria.md §4.5): tubo de
acrílico de 1,03 m y 25 mm de diámetro interior, sin pestaña, 21 °C; micrófono de 1/4" a 30 mm
dentro del tubo y de 1/2" a 0,5 m en el eje, en cámara anecoica. La fuente es confiable entre
550 y 2880 Hz.

Las mediciones son autoespectros sin calibración absoluta documentada (bloqueo B8): se compara
la **forma** (desviación estándar del error), no el nivel.
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from acoustic_source_modeling.data.loaders import tube_103
from acoustic_source_modeling.models.thevenin import AcousticTheveninSource
from acoustic_source_modeling.physics.air import AirProperties
from acoustic_source_modeling.physics.radiation import UnflangedLowKa, simple_source_pressure

from .loudspeaker import TUBES

LENGTH, RADIUS, R_FAR, T_CELSIUS, MIC_INSIDE = 1.03, 0.0125, 0.5, 21.0, 0.03
TRUSTED = (550.0, 2880.0)


def spl(p) -> NDArray[np.float64]:
    return 20 * np.log10(np.abs(p) / 20e-6)


def band_stats(f, err_db, lo, hi) -> dict:
    e = err_db[(f >= lo) & (f <= hi)]
    return {"rms": float(np.sqrt(np.mean(e**2))), "bias": float(np.mean(e)), "std": float(np.std(e))}


@dataclass(frozen=True)
class Tube103Result:
    f: NDArray[np.float64]
    model_mic_db: NDArray[np.float64]
    meas_mic_db: NDArray[np.float64]
    model_far_db: NDArray[np.float64]
    meas_far_db: NDArray[np.float64]
    stats_mic: dict
    stats_far: dict
    mic_position: float
    model: str


def simulate(model: str = "zwikker_kosten", mic_position: float = MIC_INSIDE, length: float = LENGTH,
             band: tuple[float, float] = TRUSTED) -> Tube103Result:
    if model not in TUBES:
        raise ValueError(f"modelo desconocido: {model}")
    if not 0 <= mic_position < length:
        raise ValueError("la posición del micrófono debe estar dentro del tubo")
    m = tube_103()
    f, w = m.f, 2 * np.pi * m.f
    air = AirProperties.from_temperature(T_CELSIUS)
    tube = TUBES[model]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)  # ka > 0,5 sobre 2,19 kHz: se informa en la interfaz
        zr = UnflangedLowKa().acoustic_impedance(w, air, RADIUS)
    sol = AcousticTheveninSource(m.ps, m.zs).drive(tube(RADIUS, length).abcd(w, air), zr)
    if mic_position > 0:
        t = tube(RADIUS, mic_position).abcd(w, air).m
        p_mic = t[..., 0, 0] * sol.p_out + t[..., 0, 1] * sol.u_out
    else:
        p_mic = sol.p_out
    p_far = simple_source_pressure(sol.u_out, w, air, R_FAR)  # campo libre (anecoica): Ω = 4π
    mm, mf = spl(p_mic), spl(p_far)
    em, ef = spl(m.p_mouth), spl(m.p_far)
    return Tube103Result(f, mm, em, mf, ef, band_stats(f, mm - em, *band), band_stats(f, mf - ef, *band),
                         mic_position, model)
