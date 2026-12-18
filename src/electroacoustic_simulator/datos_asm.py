"""Archivos del repositorio AcousticSourceModeling que usa el simulador.

Las mediciones de la tesis (``legacy/validacion_ver10_2020``), los resultados publicados
(``docs/resultados``) y el catálogo (``data/external``) son del repositorio, no del paquete
``acoustic-source-modeling``. Como con AcousticBeamforming, el simulador necesita el clon instalado
en modo editable; aquí se ubica y se leen las mediciones con los lectores del paquete, con rutas
explícitas. Procedencia de cada archivo: ``docs/datos.md`` de AcousticSourceModeling.
"""

from __future__ import annotations

from pathlib import Path

import acoustic_source_modeling
from acoustic_source_modeling.data.loaders import (
    ImpedanceMeasurement,
    TubeMeasurement,
    load_rew_impedance,
    load_tube_measurement,
)

ASM_ROOT = Path(acoustic_source_modeling.__file__).resolve().parents[2]
MEDICIONES = ASM_ROOT / "legacy" / "validacion_ver10_2020"


def mediciones() -> Path:
    """Carpeta de las mediciones de la tesis, o un error que dice cómo instalar el clon."""
    if not MEDICIONES.is_dir():
        raise FileNotFoundError(
            f"no se encuentra {MEDICIONES}: el simulador necesita AcousticSourceModeling instalado desde su "
            "repositorio en modo editable (pip install -e <ruta>/AcousticSourceModeling), no desde un wheel."
        )
    return MEDICIONES


def pc68_free_air() -> ImpedanceMeasurement:
    """PC68-4 al aire libre (REW, masa añadida de 5 g)."""
    return load_rew_impedance(mediciones() / "ZE_Aire_Libre_5gr.txt")


def pc68_tube_206() -> ImpedanceMeasurement:
    """PC68-4 con el tubo de 20,6 cm en la cara delantera (REW)."""
    return load_rew_impedance(mediciones() / "ZE_Tubo_20.6CM.txt")


def tube_103() -> TubeMeasurement:
    """Tubo de 1,03 m: Thévenin del driver y presiones medidas, f = 1..3200 Hz cada 1 Hz."""
    d = mediciones()
    return load_tube_measurement(d / "source_data.mat", d / "measured_data.mat", f0=1.0, df=1.0)
