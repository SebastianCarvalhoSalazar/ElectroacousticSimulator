"""Arreglo de altavoces: banco de fuentes → diseño de filtros → campo sonoro.

La cadena pasa por el contrato de integración (``.npz`` v1): el banco lo genera
AcousticSourceModeling y AcousticBeamforming lo lee con su propio lector, que valida versión y
dimensiones. Así el simulador usa exactamente la misma interfaz que los dos repositorios.
"""

from __future__ import annotations

import tempfile
import warnings
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from acoustic_beamforming.design import ArrayDesign, design_array
from acoustic_beamforming.fir import FIRDesign, FIRSpec, design_fir
from acoustic_beamforming.geometry import Geometry, beam_geometry
from acoustic_beamforming.propagation import baffled_piston
from acoustic_beamforming.sources import SourceBank, load_source_bank
from acoustic_source_modeling.physics.air import AirProperties
from acoustic_source_modeling.simulation.montecarlo import LEGACY_SIGMA_REL
from acoustic_source_modeling.simulation.source_bank import generate_source_bank

from .presets import Loudspeaker

# Tercios de octava nominales (IEC 61260) de 125 Hz a 4 kHz, como los bancos publicados
THIRD_OCTAVES = np.array([125, 160, 200, 250, 315, 400, 500, 630, 800, 1000, 1250, 1600, 2000, 2500, 3150, 4000.0])
SIGMA_PROVENANCE = "σ de Re, Mms, Cms y Rms de la tesis, sin verificar (bloqueo B2); σ_Bl elegido por el usuario"


def make_bank(speaker: Loudspeaker, sigma_bl: float, n_sources: int, n_arrays: int = 120, seed: int = 2026,
              f: NDArray | None = None, vg: float = 2.83, t_celsius: float = 20.0) -> SourceBank:
    """Banco de fuentes por Monte Carlo, escrito y leído por el contrato .npz v1."""
    f = THIRD_OCTAVES if f is None else np.asarray(f, float)
    sigma = {**LEGACY_SIGMA_REL, "bl": float(sigma_bl)}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        bank = generate_source_bank(speaker.ts, speaker.coil, AirProperties.from_temperature(t_celsius), f,
                                    n_arrays, n_sources, sigma, seed=seed, vg=vg,
                                    notes=f"electroacoustic_simulator; σ: {SIGMA_PROVENANCE}")
    bank.metadata["provenance"] = {"bl": speaker.provenance, "sigma": SIGMA_PROVENANCE}
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "banco.npz"
        bank.save(path)
        return load_source_bank(path)


@dataclass(frozen=True)
class ArraySpec:
    n_sources: int = 16
    spacing: float = 0.089
    n_receivers: int = 37
    radius: float = 3.0
    beam_deg: float = 115.0
    half_width: int = 1

    def geometry(self) -> Geometry:
        return beam_geometry(self.n_sources, self.spacing, self.n_receivers, self.radius, self.beam_deg,
                             self.half_width)


def design(bank: SourceBank, spec: ArraySpec, target_pa: float = 1.0, method: str = "robust",
           n_estimation: int = 40, compare: tuple[str, ...] = ("tikhonov", "pinv"),
           xmax_m: float | None = None, voltage_rms: float | None = None,
           enforce_limits: bool = False) -> ArrayDesign:
    """Diseño con AcousticBeamforming. Con ``enforce_limits`` los límites se imponen en el filtro
    (solo métodos robust y tikhonov) en vez de solo advertirse."""
    return design_array(bank, spec.geometry(), target_pa, method, n_estimation=n_estimation, compare=compare,
                        limits={"xmax_m": xmax_m, "voltage_rms": voltage_rms}, enforce_limits=enforce_limits)


def fir_fft_size(fs: float, taps: int, max_df: float = 12.0) -> int:
    """Puntos K de la rejilla de diseño del FIR: potencia de 2 con fs/K ≤ max_df Hz y K ≥ taps."""
    return max(int(taps), 2 ** int(np.ceil(np.log2(fs / max_df))))


def fir_grid(spec: FIRSpec, n_fft: int, f_min: float = 20.0) -> NDArray[np.float64]:
    """Bins k·fs/K entre f_min y el final de la transición alta de la banda."""
    df = spec.fs / n_fft
    k = np.arange(int(np.ceil(f_min / df)), int(np.floor(spec.edges[3] / df)) + 1)
    return k * df


def fir(bank: SourceBank, spec: ArraySpec, fir_spec: FIRSpec, target_pa: float = 1.0, method: str = "robust",
        n_estimation: int = 40, xmax_m: float | None = None, voltage_rms: float | None = None,
        enforce_limits: bool = False, check_bank: SourceBank | None = None) -> FIRDesign:
    """Filtros FIR con AcousticBeamforming (``fir.design_fir``); ``bank`` debe estar en ``fir_grid``."""
    return design_fir(bank, spec.geometry(), target_pa, method, 0.0, n_estimation,
                      {"xmax_m": xmax_m, "voltage_rms": voltage_rms}, enforce_limits, fir_spec, check_bank)


@dataclass(frozen=True)
class FieldMap:
    x: NDArray[np.float64]
    y: NDArray[np.float64]
    spl: NDArray[np.float64]  # [ny, nx] dB re 20 µPa
    f: float


def field_map(bank: SourceBank, spec: ArraySpec, d: ArrayDesign, f: float, gains: NDArray | None = None,
              half_width: float | None = None, n: int | None = None) -> FieldMap:
    """SPL en el semiplano y > 0 delante de la pantalla, con el filtro diseñado.

    ``gains`` (n_sources,) aplica las ganancias de un arreglo real (g·q); por defecto, fuentes
    nominales. El modelo es el del diseño (campo lejano de cada pistón), así que cerca del
    arreglo (r ≲ 10·a o ka²/2) el mapa no es fiable: se recorta a r ≥ 5·a de cada fuente.

    ``n`` (puntos en x): por defecto, al menos 6 puntos por longitud de onda (entre 401 y 801),
    para no submuestrear el patrón de interferencia a frecuencias altas.
    """
    i = int(np.argmin(np.abs(bank.f - f)))
    geo = spec.geometry()
    air = bank.metadata.get("air", {})
    c, rho = float(air.get("c", 343.0)), float(air.get("rho", 1.21))
    L = spec.radius * 1.15 if half_width is None else half_width
    if n is None:
        n = int(np.clip(np.ceil(2 * L / (c / float(bank.f[i]) / 6)) + 1, 401, 801))
    x = np.linspace(-L, L, n)
    y = np.linspace(1e-3, L, n // 2 + 1)
    X, Y = np.meshgrid(x, y)
    pts = np.column_stack([X.ravel(), Y.ravel(), np.zeros(X.size)])
    H = baffled_piston(geo.sources, pts, float(bank.f[i]), bank.radius, c=c, rho=rho)
    q = d.q[i] if gains is None else gains * d.q[i]
    p = (H @ q).reshape(X.shape)
    s = 20 * np.log10(np.maximum(np.abs(p), 1e-12) / 20e-6)
    r_min = np.min(np.linalg.norm(pts[:, None, :] - geo.sources[None], axis=-1), axis=1).reshape(X.shape)
    s[r_min < 5 * bank.radius] = np.nan
    return FieldMap(x, y, s, float(bank.f[i]))
