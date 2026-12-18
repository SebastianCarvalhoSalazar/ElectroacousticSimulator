"""Altavoces predefinidos, con la procedencia de cada parámetro.

* **PC68-4 (ajustado a la medición)**: Re, Mms, Cms, Rms y la bobina LR2 se ajustan a la impedancia
  medida al aire libre (REW, 2020); Bl queda fijo en 2,579 T·m (masa añadida de 5 g), porque la
  impedancia sola no lo identifica. Es la misma ruta que genera los bancos publicados
  (AcousticSourceModeling, ``experiments/configs/banco_pc68.json``).
* **Peerless TA6FD00-04 (datasheet)**: valores del datasheet de Tymphany transcritos en la tesis;
  Rms (0,4282 N·s/m) viene del código de 2020 porque el datasheet no lo da con ese nombre.
  No hay medición de este altavoz.

Las cifras y su procedencia están en AcousticSourceModeling, ``docs/datos.md``.
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass
from functools import lru_cache

from acoustic_source_modeling.data.loaders import ImpedanceMeasurement
from acoustic_source_modeling.models.transducer import IdealInductor, TSParameters, VoiceCoilModel
from acoustic_source_modeling.validation.fitting import fit_free_air

from .datos_asm import pc68_free_air

REW_5G = TSParameters(re=3.8, bl=2.579, mms=2.16e-3, cms=0.873e-3, rms=0.550, sd=0.00212, le=0.304e-3,
                      name="PC68-4, valor inicial (Matriz_Total.m, REW, masa añadida 5 g)")
PEERLESS = TSParameters(re=3.4, bl=1.93, mms=1.43e-3, cms=907.7e-6, rms=0.4282, sd=15.2e-4, le=0.02e-3,
                        name="Peerless TA6FD00-04 (datasheet)")


@dataclass(frozen=True)
class Loudspeaker:
    key: str
    label: str
    ts: TSParameters
    coil: VoiceCoilModel
    provenance: str
    measurement: ImpedanceMeasurement | None = None
    xmax_m: float | None = None  # solo si una fuente lo documenta


# Ficha técnica del PC68-4 (Dayton Audio): Xmax = 2,0 mm; coherente con Vd = Sd·Xmax = 4,2 cm³ de la
# misma ficha, es decir, excursión de pico en un sentido. Consultada el 2026-12-09:
# https://www.parts-express.com/pedocs/specs/295-150--dayton-audio-pc68-4-specifications.pdf
PC68_XMAX_M = 2.0e-3


@lru_cache(maxsize=1)
def pc68() -> Loudspeaker:
    meas = pc68_free_air()
    fitmeas = meas.band(10, 20000).decimate_log(400)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        fit = fit_free_air(fitmeas.f, fitmeas.z, REW_5G, "lr2")
    ts = TSParameters(re=fit.ts.re, bl=fit.ts.bl, mms=fit.ts.mms, cms=fit.ts.cms, rms=fit.ts.rms, sd=fit.ts.sd,
                      name="PC68-4, LR2 ajustado a ZE_Aire_Libre_5gr.txt")
    return Loudspeaker("pc68", "Dayton Audio PC68-4 (ajustado a la medición)", ts, fit.coil,
                       "Re, Mms, Cms, Rms y bobina LR2 ajustados a la impedancia medida al aire libre "
                       "(REW, 2020); Bl = 2,579 T·m fijo (masa añadida de 5 g). Xmax = 2,0 mm: valor nominal "
                       "de la ficha técnica del fabricante, no medido en las unidades del proyecto.",
                       measurement=meas, xmax_m=PC68_XMAX_M)


def peerless() -> Loudspeaker:
    return Loudspeaker("peerless", "Peerless TA6FD00-04 (datasheet)", PEERLESS, IdealInductor(PEERLESS.le),
                       "Datasheet de Tymphany transcrito en la tesis; Rms del código de 2020. Sin medición.",
                       xmax_m=1.0e-3)


def catalog() -> dict[str, Loudspeaker]:
    return {"pc68": pc68(), "peerless": peerless()}
