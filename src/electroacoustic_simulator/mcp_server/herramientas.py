"""Herramientas del servidor MCP: los mismos servicios que usa la app, con entradas y salidas para un agente.

Cada función es síncrona y pura salvo :func:`iniciar_trayectoria` (crea un trabajo). Las salidas son modelos de
Pydantic: el SDK genera con ellas el ``outputSchema`` y el ``structuredContent``. Todas heredan de :class:`Base`, que
obliga a declarar supuestos, validez, procedencia de los parámetros, semilla y advertencias.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import warnings
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any, Literal

import numpy as np
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel, ConfigDict, Field

from .. import array, loudspeaker, presets
from .trabajos import VIDA_S, Trabajos

ES_ROOT = Path(__file__).resolve().parents[3]
TERCIOS_HZ = (20, 25, 31.5, 40, 50, 63, 80, 100, 125, 160, 200, 250, 315, 400, 500, 630, 800, 1000, 1250, 1600,
              2000, 2500, 3150, 4000, 5000, 6300, 8000, 10000, 12500, 16000, 20000)
BANDAS_CONCISAS_HZ = (125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0)
SEMILLA_APP = 2026  # la de array.make_bank, que usa la app
SEMILLA_PUBLICADA = 2026 + 306  # la de los bancos publicados con σ_Bl = 30,6 %

FormatoRespuesta = Annotated[
    Literal["conciso", "detallado"],
    Field(description="'conciso' (por defecto): cifras clave y resumen. 'detallado': añade tablas por banda o por "
                      "frecuencia (decenas de filas, nunca miles)."),
]

PROC_SIGMA_RESTO = ("σ de Re, Mms, Cms y Rms: valores de la tesis (LEGACY_SIGMA_REL), sin verificar; bloqueo B2 de "
                    "AcousticSourceModeling")
SUP_PISTON = "pistón rígido en pantalla infinita (Beranek y Mellow 2012, ec. 13.101–13.102)"
SUP_TS = "altavoz de parámetros concentrados (Thiele–Small) con bobina LR2 o inductor ideal"
SUP_SIN_ACOPLAMIENTO = "sin acoplamiento mutuo de radiación entre altavoces"
SUP_SIMULADO = "resultado de simulación, no de medición"


def _prov_sigma_bl(sigma_bl_pct: float) -> str:
    base = f"σ_Bl = {sigma_bl_pct:g} %: elegido en la llamada"
    if abs(sigma_bl_pct - 30.6) < 1e-9:
        base += (" (30,6 % es la decisión de diseño del autor del 2026-12-10, valor conservador; no es una dispersión "
                 "medida: bloqueo B2 abierto)")
    return base


# ---------------------------------------------------------------- entradas compartidas


class ParametrosTS(BaseModel):
    """Altavoz paramétrico (mismos rangos que la app). Bobina: inductor ideal Re + jωLe."""

    model_config = ConfigDict(extra="forbid")
    re_ohm: Annotated[float, Field(ge=0.1, le=100.0, description="Re, resistencia de la bobina [Ω]")]
    bl_tm: Annotated[float, Field(ge=0.1, le=50.0, description="Bl, factor de fuerza [T·m]")]
    mms_g: Annotated[float, Field(ge=0.01, le=500.0, description="Mms, masa móvil con aire de las dos caras [g]")]
    cms_mm_por_n: Annotated[float, Field(ge=0.001, le=50.0, description="Cms, compliancia de la suspensión [mm/N]")]
    rms_ns_por_m: Annotated[float, Field(ge=0.01, le=50.0, description="Rms, resistencia mecánica [N·s/m]")]
    sd_cm2: Annotated[float, Field(ge=1.0, le=2000.0, description="Sd, área efectiva del diafragma [cm²]")]
    le_mh: Annotated[float, Field(ge=0.0, le=10.0, description="Le, inductancia de la bobina [mH]")] = 0.30
    xmax_mm: Annotated[float, Field(ge=0.0, le=50.0, description="Xmax de pico en un sentido [mm]; 0 = desconocido")] = 0.0


class Tubo(BaseModel):
    """Tubo en la cara delantera (onda plana; terminación sin pestaña de baja ka)."""

    model_config = ConfigDict(extra="forbid")
    longitud_m: Annotated[float, Field(ge=0.01, le=5.0, description="longitud del tubo [m]")] = 0.2065
    radio_m: Annotated[float, Field(ge=0.002, le=0.5, description="radio interior [m]")] = 0.0325
    modelo: Annotated[Literal["zwikker_kosten", "sin_perdidas"], Field(description="pérdidas viscotérmicas o ninguna")] = "zwikker_kosten"


class Caja(BaseModel):
    """Caja cerrada rectangular en la cara trasera (Beranek y Mellow 2012, cap. 7)."""

    model_config = ConfigDict(extra="forbid")
    ancho_mm: Annotated[float, Field(ge=20.0, le=1000.0, description="ancho interior [mm]")] = 89.0
    alto_mm: Annotated[float, Field(ge=20.0, le=1000.0, description="alto interior [mm]")] = 89.0
    profundidad_mm: Annotated[float, Field(ge=15.0, le=2000.0, description="profundidad interior total [mm]")] = 100.0
    forro: Annotated[bool, Field(description="forro de 12,5 mm con Rf·d = 3ρ0c en la pared trasera (valor del "
                                             "libro, no un material medido)")] = True


AltavozClave = Annotated[
    Literal["pc68", "peerless", "parametrico"],
    Field(description="'pc68': Dayton PC68-4 ajustado a su impedancia medida (por defecto). 'peerless': TA6FD00-04 "
                      "de datasheet. 'parametrico': usar parametros_ts."),
]
ParamTSArg = Annotated[ParametrosTS | None, Field(description="solo con altavoz='parametrico'")]
SigmaBl = Annotated[float, Field(ge=0.0, le=50.0, description="σ relativa de Bl entre unidades [%]; la app ofrece "
                                                             "2, 5, 10, 20 y 30,6 (por defecto, decisión de diseño)")]
NArreglos = Annotated[int, Field(ge=12, le=240, description="arreglos simulados por Monte Carlo (la app: 60, 120 o "
                                                           "240); un tercio estima la estadística y el resto evalúa")]
Semilla = Annotated[int, Field(ge=0, le=2**31 - 1, description="semilla del Monte Carlo. 2026 es la de la app; 2332 "
                                                               "reproduce los bancos publicados con σ_Bl = 30,6 %")]


# ---------------------------------------------------------------- salidas


class Base(BaseModel):
    supuestos: list[str] = Field(description="supuestos del modelo usados en este resultado")
    validez: list[str] = Field(description="rango en que el resultado es fiable")
    procedencia: dict[str, str] = Field(description="de dónde sale cada parámetro (medición, ficha, decisión, usuario)")
    semilla: int | None = Field(description="semilla del Monte Carlo usada; null si el cálculo no usa azar")
    advertencias: list[str] = Field(description="avisos del cálculo para estas entradas")


class TS(BaseModel):
    re_ohm: float
    bl_tm: float
    mms_g: float
    cms_mm_por_n: float
    rms_ns_por_m: float
    sd_cm2: float
    fs_hz: float
    qts: float
    qes: float
    qms: float
    vas_l: float
    xmax_mm: float | None


class PuntoCurva(BaseModel):
    f_hz: float
    z_mod_ohm: float
    z_fase_deg: float
    spl_db: float
    excursion_mm: float


class InfoCaja(BaseModel):
    volumen_aire_l: float
    primer_modo_axial_hz: float
    fc_hz: float | None = Field(description="frecuencia de resonancia en caja; null con tubo")
    qtc: float | None
    rizado_db: float | None = Field(description="rizado de la respuesta (B&M ec. 7.36); null con tubo")


class ResumenAltavoz(BaseModel):
    impedancia_max_ohm: float
    f_impedancia_max_hz: float
    spl_max_db: float
    f_spl_max_hz: float
    spl_1khz_db: float | None
    excursion_max_mm: float
    f_excursion_max_hz: float
    supera_xmax: bool | None = Field(description="null si el Xmax es desconocido")


class SalidaAltavoz(Base):
    altavoz: str
    ts: TS
    condiciones: dict[str, Any]
    resumen: ResumenAltavoz
    caja: InfoCaja | None
    curva_tercios: list[PuntoCurva] | None = Field(description="solo en 'detallado': tercios de octava de la banda")


class BandaBanco(BaseModel):
    f_hz: float
    ganancia_media_mod: float
    ganancia_media_fase_deg: float
    desviacion: float = Field(description="desviación típica de la ganancia compleja respecto de la media")


class SalidaBanco(Base):
    condiciones: dict[str, Any]
    fraccion_rechazada: float | None
    huella_u_sha256: str = Field(description="SHA-256 de las velocidades U (reproducibilidad)")
    desviacion_min: float
    desviacion_max: float
    bandas: list[BandaBanco]


class BandaDiseno(BaseModel):
    f_hz: float
    contraste_db: dict[str, float] = Field(description="p5, p50, p95 en los arreglos de evaluación")
    nivel_brillante_p50_pa: float
    error_p50: float
    excursion_p95_mm: float = Field(description="p95 de la excursión de pico de la peor unidad")
    tension_max_v: float
    a_objetivo: dict[str, float] = Field(description="ganancia [dB], tensión [V] y excursión p95 [mm] necesarias "
                                                     "para alcanzar la presión objetivo")


class SalidaArreglo(Base):
    condiciones: dict[str, Any]
    f_alias_espacial_hz: float
    contraste_p50_db: dict[str, float] = Field(description="mínimo y máximo de la mediana por banda, con sus bandas")
    excursion_p95_max_mm: float
    tension_max_v: float
    supera_xmax: bool | None
    bandas: list[BandaDiseno]


class TercioFIR(BaseModel):
    f_hz: float
    contraste_p50_db: float
    nivel_brillante_p50_pa: float


class SalidaFIR(Base):
    condiciones: dict[str, Any]
    latencia_ms: float
    retardo_acustico_ms: float
    n_fft: int
    delta_f_hz: float
    apartamiento_del_ideal_db: dict[str, float]
    entrada_maxima: dict[str, float | None] = Field(description="presión pedida máxima [Pa] y [dB SPL] que mantiene la "
                                                                "excursión p95 bajo Xmax, y la frecuencia que la limita")
    ecualizacion: dict[str, Any] | None
    fuera_de_banda: dict[str, float]
    contraste_p50_db: dict[str, float]
    tercios: list[TercioFIR] | None = Field(description="solo en 'detallado'")


class LobuloRejilla(BaseModel):
    orden: list[int] = Field(description="(m_x, m_z): desplazamiento del lóbulo en múltiplos de λ/d en u_x y u_z")
    phi_deg: float
    e_deg: float
    nivel_db: float = Field(description="nivel simulado allí con el arreglo dibujado, respecto de la zona brillante")
    correlacion_h: float = Field(description="|correlación| entre las columnas de H hacia u0 y hacia el lóbulo; ≈ 1: "
                                             "ningún filtro puede separar las dos direcciones")


class Rejilla(BaseModel):
    separacion_m: float
    f_max_sin_rejilla_hz: float = Field(description="frecuencia más alta sin lóbulos de rejilla visibles para esta "
                                                    "dirección (red cuadrada, cosenos directores)")
    lobulos: list[LobuloRejilla] = Field(description="lóbulos visibles a f, del más fuerte al más débil")


class SalidaMatriz(Base):
    direccion: dict[str, float]
    f_hz: float
    contraste_db: dict[str, float]
    contraste_nominal_db: float
    pico: dict[str, float]
    ancho_3db_horizontal_deg: float | None
    excursion_p95_mm: float
    xmax_mm: float
    supera_xmax: bool
    p_brillante_sin_escalar_pa: float
    rejilla: Rejilla
    excursion_p95_por_unidad_mm: list[float] | None = Field(description="solo en 'detallado' (64 valores)")


class SalidaTrabajo(Base):
    id_trabajo: str
    estado: Literal["en_curso", "completado", "fallido"]
    progreso: dict[str, int]
    segundos: float
    caduca_s_tras_terminar: float
    resultado: dict[str, Any] | None
    error: str | None


class SalidaResultados(Base):
    tema: str
    archivo: str
    commit: str
    datos: dict[str, Any]


# ---------------------------------------------------------------- utilidades


def _err(msg: str) -> ToolError:
    return ToolError(msg)


def _altavoz(clave: str, ts: ParametrosTS | None) -> presets.Loudspeaker:
    if clave == "parametrico":
        if ts is None:
            raise _err("altavoz='parametrico' necesita parametros_ts (re_ohm, bl_tm, mms_g, cms_mm_por_n, "
                       "rms_ns_por_m, sd_cm2). O usa altavoz='pc68'.")
        from acoustic_source_modeling.models.transducer import (
            IdealInductor,
            TSParameters,
        )

        p = TSParameters(re=ts.re_ohm, bl=ts.bl_tm, mms=ts.mms_g / 1e3, cms=ts.cms_mm_por_n / 1e3,
                         rms=ts.rms_ns_por_m, sd=ts.sd_cm2 / 1e4, le=ts.le_mh / 1e3, name="Paramétrico (MCP)")
        return presets.Loudspeaker("parametrico", "Paramétrico", p, IdealInductor(ts.le_mh / 1e3),
                                   "parámetros Thiele–Small dados en la llamada; bobina = inductor ideal",
                                   xmax_m=ts.xmax_mm / 1e3 if ts.xmax_mm > 0 else None)
    if ts is not None:
        raise _err(f"parametros_ts solo vale con altavoz='parametrico' (llegó altavoz='{clave}'). Quita parametros_ts "
                   "o cambia altavoz.")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return presets.catalog()[clave]


def _prov_altavoz(sp: presets.Loudspeaker) -> dict[str, str]:
    prov = {"altavoz": sp.provenance}
    if sp.key == "pc68":
        prov["xmax"] = "2,0 mm: valor nominal de la ficha técnica de Dayton Audio, no medido en las unidades"
    elif sp.xmax_m is None:
        prov["xmax"] = "desconocido"
    return prov


def _ts(sp: presets.Loudspeaker, t_celsius: float) -> TS:
    from acoustic_source_modeling.physics.air import AirProperties

    ts, air = sp.ts, AirProperties.from_temperature(t_celsius)
    return TS(re_ohm=ts.re, bl_tm=ts.bl, mms_g=1e3 * ts.mms, cms_mm_por_n=1e3 * ts.cms, rms_ns_por_m=ts.rms,
              sd_cm2=1e4 * ts.sd, fs_hz=ts.fs, qts=ts.qts, qes=ts.qes, qms=ts.qms, vas_l=1e3 * ts.vas(air.rho, air.c),
              xmax_mm=1e3 * sp.xmax_m if sp.xmax_m else None)


def _git(root: Path) -> str:
    r = subprocess.run(["git", "-C", str(root), "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                       check=False)
    return r.stdout.strip() or "desconocido"


def _abf_root() -> Path:
    import acoustic_beamforming

    root = Path(acoustic_beamforming.__file__).resolve().parents[2]
    if not (root / "examples" / "matriz_8x8.json").exists():
        raise _err("AcousticBeamforming no está instalado desde su repositorio (faltan examples/ y results/). Instálalo "
                   "en modo editable: pip install -e <ruta>/AcousticBeamforming (etiqueta v0.2.0 o posterior).")
    return root


def _asm_root() -> Path:
    from ..datos_asm import ASM_ROOT

    if not (ASM_ROOT / "docs" / "resultados").is_dir():
        raise _err("AcousticSourceModeling no está instalado desde su repositorio (falta docs/resultados). Instálalo "
                   "en modo editable: pip install -e <ruta>/AcousticSourceModeling.")
    return ASM_ROOT


def _f_banda(f_min_hz: float, f_max_hz: float) -> None:
    if f_min_hz >= f_max_hz:
        raise _err(f"f_min_hz ({f_min_hz:g}) debe ser menor que f_max_hz ({f_max_hz:g}).")


# ---------------------------------------------------------------- 1. altavoz


def simular_altavoz(
    altavoz: AltavozClave = "pc68",
    parametros_ts: ParamTSArg = None,
    tension_v: Annotated[float, Field(ge=0.01, le=100.0, description="tensión en bornes [V RMS]")] = 2.83,
    distancia_m: Annotated[float, Field(ge=0.05, le=50.0, description="distancia en el eje para el nivel [m]")] = 1.0,
    temperatura_c: Annotated[float, Field(ge=-10.0, le=45.0, description="temperatura del aire [°C]")] = 20.0,
    f_min_hz: Annotated[float, Field(ge=10.0, le=20000.0, description="inicio de la banda [Hz]")] = 10.0,
    f_max_hz: Annotated[float, Field(ge=10.0, le=20000.0, description="fin de la banda [Hz]")] = 20000.0,
    tubo: Annotated[Tubo | None, Field(description="tubo en la cara delantera; null = sin tubo")] = None,
    caja: Annotated[Caja | None, Field(description="caja cerrada en la cara trasera; null = pantalla infinita "
                                                   "con las dos caras radiando")] = None,
    response_format: FormatoRespuesta = "conciso",
) -> SalidaAltavoz:
    """Simula un altavoz (impedancia, nivel en el eje, excursión) en pantalla infinita, con tubo delantero o caja
    cerrada trasera opcionales. 400 frecuencias logarítmicas en la banda, como la app. Con caja devuelve también el
    volumen de aire, f_C, Q_TC, el rizado y el primer modo axial. Tarda ~0,01 s; con caja ~2 s."""
    _f_banda(f_min_hz, f_max_hz)
    sp = _altavoz(altavoz, parametros_ts)
    if caja is not None and not loudspeaker.HAS_ENCLOSURE:
        raise _err("La versión instalada de AcousticSourceModeling no trae la caja cerrada (physics/enclosure.py). "
                   "Actualízala o llama sin 'caja'.")
    tube = loudspeaker.TubeSpec(tubo.longitud_m, tubo.radio_m, tubo.modelo) if tubo else None
    box = loudspeaker.BoxSpec(caja.ancho_mm / 1e3, caja.alto_mm / 1e3, caja.profundidad_mm / 1e3, caja.forro) if caja else None
    centros = np.array([f for f in TERCIOS_HZ if f_min_hz <= f <= f_max_hz], float)
    f = np.unique(np.concatenate([loudspeaker.log_frequencies(f_min_hz, f_max_hz), centros]))
    try:
        r = loudspeaker.simulate(sp, f, vg=tension_v, r=distancia_m, t_celsius=temperatura_c, tube=tube, box=box)
    except ValueError as e:
        raise _err(f"{e}. Ajusta las dimensiones de la caja o del tubo.") from e
    z, x = np.abs(r.ze), 1e3 * r.excursion_peak
    i_z, i_s, i_x = int(np.argmax(z)), int(np.argmax(r.spl_axis)), int(np.argmax(x))
    i_1k = np.flatnonzero(np.isclose(f, 1000.0))
    supera = None if sp.xmax_m is None else bool(np.any(r.excursion_peak > sp.xmax_m))
    curva = None
    if response_format == "detallado":
        idx = [int(np.flatnonzero(np.isclose(f, c))[0]) for c in centros]
        curva = [PuntoCurva(f_hz=float(f[i]), z_mod_ohm=float(z[i]), z_fase_deg=float(np.degrees(np.angle(r.ze[i]))),
                            spl_db=float(r.spl_axis[i]), excursion_mm=float(x[i])) for i in idx]
    sup = [SUP_TS, SUP_SIMULADO]
    sup.append("cara delantera en pantalla infinita; caja trasera rígida, sin fugas, pistón cuadrado equivalente"
               if box else ("tubo de onda plana con terminación sin pestaña" if tube else SUP_PISTON + ", dos caras"))
    return SalidaAltavoz(
        supuestos=sup,
        validez=["excursión pequeña frente a Xmax", "por debajo de la ruptura modal del diafragma",
                 "nivel en el eje de campo lejano (r ≫ a y r ≫ k·a²/2)"],
        procedencia=_prov_altavoz(sp) | ({"forro": "Rf·d = 3ρ0c de B&M fig. 7.12, no medido"} if caja and caja.forro else {}),
        semilla=None, advertencias=list(r.notes), altavoz=sp.label, ts=_ts(sp, temperatura_c),
        condiciones={"tension_v": tension_v, "distancia_m": distancia_m, "temperatura_c": temperatura_c,
                     "banda_hz": [f_min_hz, f_max_hz], "n_frecuencias": int(f.size),
                     "tubo": tubo.model_dump() if tubo else None, "caja": caja.model_dump() if caja else None},
        resumen=ResumenAltavoz(impedancia_max_ohm=float(z[i_z]), f_impedancia_max_hz=float(f[i_z]),
                               spl_max_db=float(r.spl_axis[i_s]), f_spl_max_hz=float(f[i_s]),
                               spl_1khz_db=float(r.spl_axis[i_1k[0]]) if i_1k.size else None,
                               excursion_max_mm=float(x[i_x]), f_excursion_max_hz=float(f[i_x]), supera_xmax=supera),
        caja=InfoCaja(volumen_aire_l=r.box.air_volume_l, primer_modo_axial_hz=r.box.first_axial_mode_hz,
                      fc_hz=r.box.fc, qtc=r.box.qtc, rizado_db=r.box.ripple_db) if r.box else None,
        curva_tercios=curva)


# ---------------------------------------------------------------- 2. banco


@lru_cache(maxsize=8)
def _banco(clave: str, ts_json: str | None, sigma_bl_pct: float, n_fuentes: int, n_arreglos: int, semilla: int,
           f: tuple[float, ...] | None, tension_v: float, temperatura_c: float):
    sp = _altavoz(clave, ParametrosTS.model_validate_json(ts_json) if ts_json else None)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return array.make_bank(sp, sigma_bl_pct / 100, n_fuentes, n_arreglos, seed=semilla,
                               f=None if f is None else np.array(f), vg=tension_v, t_celsius=temperatura_c)


def _banco_de(altavoz, parametros_ts, sigma_bl_pct, n_fuentes, n_arreglos, semilla, f=None, tension_v=2.83,
              temperatura_c=20.0):
    _altavoz(altavoz, parametros_ts)  # valida la combinación antes de cachear
    return _banco(altavoz, parametros_ts.model_dump_json() if parametros_ts else None, float(sigma_bl_pct),
                  int(n_fuentes), int(n_arreglos), int(semilla), None if f is None else tuple(map(float, f)),
                  float(tension_v), float(temperatura_c))


def generar_banco(
    altavoz: AltavozClave = "pc68",
    parametros_ts: ParamTSArg = None,
    sigma_bl_pct: SigmaBl = 30.6,
    n_fuentes: Annotated[int, Field(ge=2, le=64, description="unidades por arreglo")] = 16,
    n_arreglos: NArreglos = 120,
    semilla: Semilla = SEMILLA_APP,
    tension_v: Annotated[float, Field(ge=0.01, le=100.0, description="tensión de referencia [V RMS]")] = 2.83,
    temperatura_c: Annotated[float, Field(ge=-10.0, le=45.0, description="temperatura del aire [°C]")] = 20.0,
    response_format: FormatoRespuesta = "conciso",
) -> SalidaBanco:
    """Genera el banco Monte Carlo de unidades con dispersión de parámetros (16 tercios de octava, 125 Hz–4 kHz) y
    resume la estadística de la ganancia de cada unidad respecto de la nominal. Es el mismo banco que usan las
    herramientas de diseño con los mismos argumentos. Tarda ~0,5 s con 16 × 120."""
    b = _banco_de(altavoz, parametros_ts, sigma_bl_pct, n_fuentes, n_arreglos, semilla, None, tension_v, temperatura_c)
    sp = _altavoz(altavoz, parametros_ts)
    mu, var = b.gain_statistics()
    s = np.sqrt(var)
    filas = [BandaBanco(f_hz=float(fb), ganancia_media_mod=float(abs(m)), ganancia_media_fase_deg=float(np.degrees(np.angle(m))),
                        desviacion=float(sd)) for fb, m, sd in zip(b.f, mu, s)]
    if response_format == "conciso":
        filas = [x for x in filas if x.f_hz in BANDAS_CONCISAS_HZ]
    return SalidaBanco(
        supuestos=[SUP_TS, ("dispersión gaussiana relativa de Re, Bl, Mms, Cms y Rms; unidades con parámetros no "
                            "físicos rechazadas y vueltas a sortear"), SUP_SIMULADO],
        validez=["la estadística vale lo que valen las σ supuestas (bloqueo B2)"],
        procedencia=_prov_altavoz(sp) | {"sigma_bl": _prov_sigma_bl(sigma_bl_pct), "sigma_resto": PROC_SIGMA_RESTO},
        semilla=semilla, advertencias=[],
        condiciones={"altavoz": sp.label, "sigma_bl_pct": sigma_bl_pct, "n_fuentes": n_fuentes, "n_arreglos": n_arreglos,
                     "tension_v": tension_v, "temperatura_c": temperatura_c},
        fraccion_rechazada=b.metadata.get("rejected_fraction"),
        huella_u_sha256=hashlib.sha256(np.ascontiguousarray(b.u).tobytes()).hexdigest(),
        desviacion_min=float(s.min()), desviacion_max=float(s.max()), bandas=filas)


# ---------------------------------------------------------------- 3. arreglo lineal

Metodo = Annotated[Literal["robust", "tikhonov", "pinv", "acc"],
                   Field(description="'robust': PM robusto frente a la dispersión (por defecto); 'tikhonov', 'pinv': "
                                     "PM clásicos; 'acc': control de contraste acústico")]


def _geom(n_fuentes, separacion_m, radio_receptores_m, direccion_brillante_deg):
    return array.ArraySpec(n_sources=n_fuentes, spacing=separacion_m, radius=radio_receptores_m,
                           beam_deg=direccion_brillante_deg)


def _xmax(sp, xmax_mm):
    if xmax_mm is None:
        return sp.xmax_m
    return xmax_mm / 1e3 if xmax_mm > 0 else None




def disenar_arreglo(
    altavoz: AltavozClave = "pc68",
    parametros_ts: ParamTSArg = None,
    sigma_bl_pct: SigmaBl = 30.6,
    n_arreglos: NArreglos = 120,
    semilla: Semilla = SEMILLA_APP,
    n_fuentes: Annotated[int, Field(ge=2, le=32, description="altavoces del arreglo lineal")] = 16,
    separacion_m: Annotated[float, Field(ge=0.01, le=1.0, description="separación entre centros [m]")] = 0.089,
    radio_receptores_m: Annotated[float, Field(ge=0.5, le=20.0, description="radio del semicírculo de control [m]")] = 3.0,
    direccion_brillante_deg: Annotated[int, Field(ge=10, le=170, description="dirección de la zona brillante [°] "
                                                                            "(90 = al frente)")] = 115,
    metodo: Metodo = "robust",
    presion_objetivo_pa: Annotated[float, Field(ge=0.01, le=20.0, description="presión pedida en la zona brillante "
                                                                             "[Pa RMS]")] = 1.0,
    xmax_mm: Annotated[float | None, Field(ge=0.0, le=50.0, description="Xmax [mm]; null = el del altavoz (2,0 mm el "
                                                                         "PC68-4); 0 = desconocido")] = None,
    tension_max_v: Annotated[float, Field(ge=0.0, le=200.0, description="tensión máxima [V RMS]; 0 = sin límite")] = 0.0,
    imponer_limites: Annotated[bool, Field(description="imponer Xmax y tensión en el diseño (solo robust y tikhonov); "
                                                       "si no, solo se advierte")] = False,
    response_format: FormatoRespuesta = "conciso",
) -> SalidaArreglo:
    """Diseña los filtros por frecuencia de un arreglo lineal en pantalla para una zona brillante y una oscura, con
    el banco Monte Carlo de las mismas entradas, y evalúa contraste, nivel, excursión y tensión en arreglos no usados
    en el diseño (16 tercios, 125 Hz–4 kHz). Tarda ~0,6 s con 16 × 120."""
    sp = _altavoz(altavoz, parametros_ts)
    xm = _xmax(sp, xmax_mm)
    vl = tension_max_v if tension_max_v > 0 else None
    if imponer_limites and (metodo not in ("robust", "tikhonov") or (xm is None and vl is None)):
        raise _err("imponer_limites necesita metodo 'robust' o 'tikhonov' y un Xmax o una tensión máxima. Cambia el "
                   "método, da xmax_mm > 0 o tension_max_v > 0, o pon imponer_limites=false.")
    b = _banco_de(altavoz, parametros_ts, sigma_bl_pct, n_fuentes, n_arreglos, semilla)
    compare = () if imponer_limites else tuple(m for m in ("tikhonov", "pinv") if m != metodo)
    try:
        d = array.design(b, _geom(n_fuentes, separacion_m, radio_receptores_m, direccion_brillante_deg),
                         presion_objetivo_pa, metodo, n_estimation=n_arreglos // 3, compare=compare, xmax_m=xm,
                         voltage_rms=vl, enforce_limits=imponer_limites)
    except ValueError as e:
        raise _err(f"{e}. Revisa la geometría o el método.") from e
    filas = []
    for p in d.performance:
        a = p["actual"]
        filas.append(BandaDiseno(
            f_hz=p["f_Hz"], contraste_db=a["AC_dB"], nivel_brillante_p50_pa=a["bright_rms_pa"]["p50"],
            error_p50=a["err_all"]["p50"], excursion_p95_mm=1e3 * p["excursion_peak_m"]["p95_max_unit"],
            tension_max_v=p["voltage_max_rms"],
            a_objetivo={"ganancia_db": p["at_target"]["gain_dB"], "tension_max_v": p["at_target"]["voltage_max_rms"],
                        "excursion_p95_mm": 1e3 * p["at_target"]["excursion_p95_max_unit_m"]}))
    ac = [x.contraste_db["p50"] for x in filas]
    i0, i1 = int(np.argmin(ac)), int(np.argmax(ac))
    ex = max(x.excursion_p95_mm for x in filas)
    out = filas if response_format == "detallado" else [x for x in filas if x.f_hz in BANDAS_CONCISAS_HZ]
    return SalidaArreglo(
        supuestos=[SUP_TS, SUP_PISTON + " para cada altavoz", SUP_SIN_ACOPLAMIENTO,
                   "receptores en un semicírculo a radio fijo; zona brillante de 3 receptores", SUP_SIMULADO],
        validez=["campo lejano de cada pistón; receptores lejos de cada altavoz",
                 f"por debajo de c/(2d) = {d.report['f_spatial_alias_Hz']:.0f} Hz no hay aliasing espacial"],
        procedencia=_prov_altavoz(sp) | {"sigma_bl": _prov_sigma_bl(sigma_bl_pct), "sigma_resto": PROC_SIGMA_RESTO,
                                         "estadistica": f"{n_arreglos // 3} arreglos de diseño; evaluación en "
                                                        f"{n_arreglos - n_arreglos // 3} no usados"},
        semilla=semilla, advertencias=list(d.warnings),
        condiciones={"metodo": metodo, "n_fuentes": n_fuentes, "separacion_m": separacion_m,
                     "radio_receptores_m": radio_receptores_m, "direccion_brillante_deg": direccion_brillante_deg,
                     "presion_objetivo_pa": presion_objetivo_pa, "xmax_mm": None if xm is None else 1e3 * xm,
                     "tension_max_v": vl, "imponer_limites": imponer_limites, "sigma_bl_pct": sigma_bl_pct,
                     "n_arreglos": n_arreglos},
        f_alias_espacial_hz=d.report["f_spatial_alias_Hz"],
        contraste_p50_db={"min": ac[i0], "f_min_hz": filas[i0].f_hz, "max": ac[i1], "f_max_hz": filas[i1].f_hz},
        excursion_p95_max_mm=ex, tension_max_v=max(x.tension_max_v for x in filas),
        supera_xmax=None if xm is None else bool(ex > 1e3 * xm), bandas=out)


# ---------------------------------------------------------------- 4. FIR


def disenar_fir(
    altavoz: AltavozClave = "pc68",
    parametros_ts: ParamTSArg = None,
    sigma_bl_pct: SigmaBl = 30.6,
    n_arreglos: Annotated[int, Field(ge=12, le=120, description="arreglos simulados (la app: 60 o 120)")] = 120,
    semilla: Semilla = SEMILLA_APP,
    n_fuentes: Annotated[int, Field(ge=2, le=32, description="altavoces del arreglo lineal")] = 16,
    separacion_m: Annotated[float, Field(ge=0.01, le=1.0, description="separación entre centros [m]")] = 0.089,
    radio_receptores_m: Annotated[float, Field(ge=0.5, le=20.0, description="radio del semicírculo de control [m]")] = 3.0,
    direccion_brillante_deg: Annotated[int, Field(ge=10, le=170, description="dirección de la zona brillante [°]")] = 115,
    metodo: Annotated[Literal["robust", "tikhonov"], Field(description="método del diseño por frecuencia")] = "robust",
    xmax_mm: Annotated[float | None, Field(ge=0.0, le=50.0, description="Xmax [mm]; null = el del altavoz; 0 = "
                                                                         "desconocido")] = None,
    imponer_xmax: Annotated[bool | None, Field(description="imponer Xmax en el diseño; null = sí si hay Xmax (como "
                                                           "la app)")] = None,
    fs_hz: Annotated[Literal[44100, 48000, 96000], Field(description="frecuencia de muestreo [Hz]")] = 48000,
    coeficientes: Annotated[Literal[512, 1024, 2048, 4096], Field(description="longitud del FIR; latencia = "
                                                                             "coeficientes/(2·fs)")] = 2048,
    ventana: Annotated[Literal["tukey", "rect", "hann"], Field(description="ventana (Tukey α = 0,5)")] = "tukey",
    banda_inferior_hz: Annotated[Literal[80, 100, 125, 160, 200, 250], Field(description="tercio inferior de la banda "
                                                                                       "de control [Hz]")] = 125,
    banda_superior_hz: Annotated[Literal[2000, 2500, 3150, 4000, 5000], Field(description="tercio superior [Hz]")] = 4000,
    ecualizar_desde_hz: Annotated[Literal[125, 160, 200, 250, 315] | None,
                                  Field(description="inicio de la ecualización común del nivel [Hz], dentro de la "
                                                    "banda; null = sin ecualizar")] = 200,
    response_format: FormatoRespuesta = "conciso",
) -> SalidaFIR:
    """Diseña filtros FIR implementables (uno por altavoz) por muestreo en frecuencia del diseño robusto, con el
    banco Monte Carlo en la rejilla de la FFT, y los compara con el diseño ideal por frecuencia en arreglos no usados.
    Devuelve latencia, apartamiento del ideal, entrada máxima por Xmax y ecualización; no devuelve los coeficientes.
    Tarda ~15 s con los valores por defecto."""
    from acoustic_beamforming.fir import EQ_CANDIDATES_HZ, FIRSpec

    sp = _altavoz(altavoz, parametros_ts)
    xm = _xmax(sp, xmax_mm)
    enforce = (xm is not None) if imponer_xmax is None else imponer_xmax
    if enforce and xm is None:
        raise _err("imponer_xmax=true necesita un Xmax: da xmax_mm > 0 o usa un altavoz con Xmax conocido.")
    if ecualizar_desde_hz is not None and not banda_inferior_hz <= ecualizar_desde_hz <= banda_superior_hz:
        raise _err(f"ecualizar_desde_hz debe estar entre banda_inferior_hz ({banda_inferior_hz}) y banda_superior_hz "
                   f"({banda_superior_hz}); opciones de la app: {[int(x) for x in EQ_CANDIDATES_HZ]}, o null.")
    spec = FIRSpec(fs=float(fs_hz), taps=int(coeficientes), window=ventana, alpha=0.5,
                   band_hz=(float(banda_inferior_hz), float(banda_superior_hz)),
                   eq_low_hz=None if ecualizar_desde_hz is None else float(ecualizar_desde_hz))
    n_fft = array.fir_fft_size(spec.fs, spec.taps)
    grid = array.fir_grid(spec, n_fft)
    bank = _banco_de(altavoz, parametros_ts, sigma_bl_pct, n_fuentes, n_arreglos, semilla, f=grid)
    chk = _banco_de(altavoz, parametros_ts, sigma_bl_pct, n_fuentes, n_arreglos, semilla)
    try:
        d = array.fir(bank, _geom(n_fuentes, separacion_m, radio_receptores_m, direccion_brillante_deg), spec, 1.0,
                      metodo, n_arreglos // 3, xmax_m=xm, enforce_limits=enforce, check_bank=chk)
    except ValueError as e:
        raise _err(f"{e}. Revisa la banda, la geometría o el método.") from e
    r = d.report
    ter = [TercioFIR(f_hz=float(t["fc_Hz"]), contraste_p50_db=t["AC_dB"]["p50"],
                     nivel_brillante_p50_pa=t["bright_rms_pa"]["p50"]) for t in r["third_octaves"]]
    ac = [t.contraste_p50_db for t in ter]
    eq = None
    if r.get("eq"):
        eq = {k: r["eq"][k] for k in ("low_hz", "high_hz", "max_boost_dB", "flatness_eval") if k in r["eq"]}
    mi = r.get("max_input") or {}
    return SalidaFIR(
        supuestos=[SUP_TS, SUP_PISTON + " para cada altavoz", SUP_SIN_ACOPLAMIENTO,
                   "frecuencia de muestreo, banda, coeficientes y ventana elegidos, no medidos",
                   "ecualización común calculada con arreglos simulados (mediana), no con mediciones", SUP_SIMULADO],
        validez=["métricas por tercio de octava con espectro plano", "campo lejano de cada pistón"],
        procedencia=_prov_altavoz(sp) | {"sigma_bl": _prov_sigma_bl(sigma_bl_pct), "sigma_resto": PROC_SIGMA_RESTO},
        semilla=semilla, advertencias=list(d.warnings),
        condiciones={"metodo": metodo, "fs_hz": fs_hz, "coeficientes": coeficientes, "ventana": ventana,
                     "banda_hz": [banda_inferior_hz, banda_superior_hz], "ecualizar_desde_hz": ecualizar_desde_hz,
                     "xmax_mm": None if xm is None else 1e3 * xm, "imponer_xmax": enforce, "n_fuentes": n_fuentes,
                     "sigma_bl_pct": sigma_bl_pct, "n_arreglos": n_arreglos},
        latencia_ms=r["fir"]["latency_ms"], retardo_acustico_ms=r["fir"]["acoustic_delay_ms"], n_fft=n_fft,
        delta_f_hz=spec.fs / n_fft,
        apartamiento_del_ideal_db={"contraste": r["check_summary"]["max_abs_dAC_dB"],
                                   "nivel": r["check_summary"]["max_abs_dlevel_dB"]},
        entrada_maxima={"pa": mi.get("pa"), "db_spl": mi.get("dB_SPL"), "f_limitante_hz": mi.get("limiting_f_Hz")},
        ecualizacion=eq,
        fuera_de_banda={"ganancia_bajo_db": r["out_of_band"]["gain_below_dB"],
                        "ganancia_sobre_db": r["out_of_band"]["gain_above_dB"]},
        contraste_p50_db={"min": min(ac), "max": max(ac)},
        tercios=ter if response_format == "detallado" else None)


# ---------------------------------------------------------------- 5. matriz 8 × 8

F_BANCO_MATRIZ = (125, 160, 200, 250, 315, 400, 500, 630, 800, 1000, 1250, 1600, 2000, 2500, 3150, 4000)


def _cfg_matriz() -> tuple[dict, Path]:
    p = _abf_root() / "examples" / "matriz_8x8.json"
    return json.loads(p.read_text(encoding="utf-8")), p.parent


@lru_cache(maxsize=4)
def _matriz(f_hz: float):
    from acoustic_beamforming.matrix import Matriz

    cfg, base = _cfg_matriz()
    return Matriz({**cfg, "f_Hz": float(f_hz)}, base)


def _xmax_ficha_pc68() -> float:
    p = _abf_root() / "examples" / "diseno_pc68_xmax.json"
    return float(json.loads(p.read_text(encoding="utf-8"))["limits"]["xmax_m"])


def _ordenes(m_max: int = 3):
    return [(i, j) for i in range(-m_max, m_max + 1) for j in range(-m_max, m_max + 1) if (i, j) != (0, 0)]


def _lobulos_rejilla(u0, d: float, f: float, c: float):
    """Lóbulos de rejilla visibles de una red cuadrada de paso d en el plano x–z (normal +y), en cosenos directores:
    u_m = u0 + (m_x, m_z)·λ/d, visibles si u_x² + u_z² ≤ 1. En el plano horizontal (e = 0) coincide con
    ``steering.grating_lobe_deg``: sin φ_m = sin φ0 − m·λ/d."""
    s = c / f / d
    out = []
    for mx, mz in _ordenes():
        ux, uz = u0[0] + mx * s, u0[2] + mz * s
        if ux * ux + uz * uz <= 1.0:
            out.append(((mx, mz), np.array([ux, np.sqrt(1.0 - ux * ux - uz * uz), uz])))
    return out


def _f_sin_rejilla(u0, d: float, c: float) -> float:
    """Menor f a la que aparece algún lóbulo de rejilla: con s = λ/d, el orden m es visible si
    |m|²s² + 2(u0·m)s + (u_x² + u_z² − 1) ≤ 0, es decir, s ≤ s₊ (raíz positiva). f = c/(d·s₊), mínimo sobre m.
    En e = 0 se reduce a c/(d(1 + |sin φ0|)) (``steering.grating_lobe_free_max_hz``)."""
    best = np.inf
    for mx, mz in _ordenes():
        a, b, cc = mx * mx + mz * mz, mx * u0[0] + mz * u0[2], u0[0] ** 2 + u0[2] ** 2 - 1.0
        sp = (-b + np.sqrt(b * b - a * cc)) / a
        best = min(best, c / (d * sp))
    return float(best)


def disenar_matriz(
    phi_deg: Annotated[float, Field(ge=-85.0, le=85.0, description="azimut pedido [°]; > 0 hacia la derecha de quien "
                                                                  "mira la matriz de frente")] = 40.0,
    e_deg: Annotated[float, Field(ge=-85.0, le=85.0, description="elevación pedida [°]; > 0 hacia arriba")] = 0.0,
    f_hz: Annotated[Literal[125, 160, 200, 250, 315, 400, 500, 630, 800, 1000, 1250, 1600, 2000, 2500, 3150, 4000],
                    Field(description="frecuencia [Hz]: un tercio de octava del banco publicado de 64 unidades")] = 1000,
    response_format: FormatoRespuesta = "conciso",
) -> SalidaMatriz:
    """Diseña la matriz plana 8 × 8 de PC68-4 (separación 89 mm) para dirigir el haz a (φ, e) con el PM robusto de la
    configuración publicada de AcousticBeamforming (banco de 120 × 64 unidades, σ_Bl = 30,6 %), escala los filtros
    para 1 Pa en la zona brillante a 3 m con unidades nominales y evalúa contraste en 80 arreglos no usados, haz,
    excursión frente a Xmax y lóbulos de rejilla en los dos planos. Tarda ~0,5 s (la primera llamada a una frecuencia
    carga el banco)."""
    from acoustic_beamforming.matrix import escalar, medir, nivel_direccion_db
    from acoustic_beamforming.steering import angles, direction

    cfg, _ = _cfg_matriz()
    mz = _matriz(float(f_hz))
    u0 = direction(phi_deg, e_deg)
    xmax = _xmax_ficha_pc68()
    q, pb0 = escalar(mz, u0, mz.design(u0)[0], float(cfg["presion_objetivo_Pa"]))
    m = medir(mz, u0, q, xmax)
    d = float(cfg["matriz"]["separacion_m"])
    U = mz.g_eval[mz.k_dib] * q
    h0 = mz.H(mz.R * u0[None])[0]
    lob = []
    for o, ur in _lobulos_rejilla(u0, d, float(f_hz), mz.c):
        hr = mz.H(mz.R * ur[None])[0]
        ph, el = angles(ur)
        lob.append(LobuloRejilla(orden=list(o), phi_deg=float(ph), e_deg=float(el),
                                 nivel_db=nivel_direccion_db(mz, U, ur, m["p_brillante_dibujado_Pa"]),
                                 correlacion_h=float(abs(np.vdot(h0, hr)) / (np.linalg.norm(h0) * np.linalg.norm(hr)))))
    lob.sort(key=lambda x: -x.nivel_db)
    rej = Rejilla(separacion_m=d, f_max_sin_rejilla_hz=_f_sin_rejilla(u0, d, mz.c), lobulos=lob)
    adv = []
    if lob:
        adv.append(f"{len(lob)} lóbulo(s) de rejilla visible(s): f = {f_hz} Hz supera "
                   f"{rej.f_max_sin_rejilla_hz:.0f} Hz para esta dirección")
    if m["supera_xmax"]:
        adv.append("la excursión p95 supera Xmax para 1 Pa: el modelo lineal no vale ahí")
    por_unidad = None
    if response_format == "detallado":
        x = np.sqrt(2) * np.abs(mz.g_eval * q) / (2 * np.pi * mz.f * np.pi * mz.radius ** 2)
        por_unidad = [float(v) for v in 1e3 * np.percentile(x, 95, axis=0)]
    return SalidaMatriz(
        supuestos=[SUP_PISTON + " para cada unidad", "campo lejano de cada pistón", SUP_SIN_ACOPLAMIENTO,
                   "régimen estacionario de una dirección (sin transitorio de cambio de filtro)",
                   ("filtros escalados para la presión objetivo con unidades nominales (el escalado no cambia el "
                    "contraste)"), SUP_SIMULADO],
        validez=["direcciones del hemisferio frontal; evaluación en 6000 direcciones a 3 m",
                 "excursión de pico x = √2·|g·q|/(ω·Sd) frente a Xmax de ficha"],
        procedencia={"banco": f"{mz.bank_path.name} (AcousticBeamforming, SHA-256 en results/matriz_8x8/resumen.json)",
                     "sigma_bl": _prov_sigma_bl(30.6), "sigma_resto": PROC_SIGMA_RESTO,
                     "xmax": "2,0 mm: ficha técnica del PC68-4, no medido",
                     "configuracion": "examples/matriz_8x8.json de AcousticBeamforming"},
        semilla=int(mz.bank.metadata.get("seed", SEMILLA_PUBLICADA)), advertencias=adv,
        direccion={"phi_deg": phi_deg, "e_deg": e_deg}, f_hz=float(f_hz), contraste_db=m["contraste_dB"],
        contraste_nominal_db=m["contraste_nominal_dB"], pico=m["pico"],
        ancho_3db_horizontal_deg=m["ancho_3dB_horizontal_deg"], excursion_p95_mm=m["excursion_p95_mm"],
        xmax_mm=m["xmax_mm"], supera_xmax=m["supera_xmax"], p_brillante_sin_escalar_pa=pb0, rejilla=rej,
        excursion_p95_por_unidad_mm=por_unidad)


# ---------------------------------------------------------------- 6. trayectoria (trabajo)

TRABAJOS = Trabajos()


def _resumen_trayectoria(res: dict, detallado: bool) -> dict:
    nombres = [str(x.get("nombre", "")) for x in _cfg_matriz()[0]["trayectoria"]]
    c = res["contraste"]
    p50 = np.median(c, axis=1)
    out = {"n_instantes": len(res["t"]),
           "contraste_p50_db": {"min": float(p50.min()), "max": float(p50.max())},
           "contraste_p5_min_db": float(np.percentile(c, 5, axis=1).min()),
           "dif_deg": {"mediana": float(np.median(res["dif_deg"])), "p95": float(np.percentile(res["dif_deg"], 95)),
                       "max": float(res["dif_deg"].max())},
           "segmentos": [{"segmento": int(s), "nombre": nombres[int(s)], "n": int((res["segmento"] == s).sum()),
                          "contraste_p50_mediana_db": float(np.median(p50[res["segmento"] == s])),
                          "dif_max_deg": float(res["dif_deg"][res["segmento"] == s].max())}
                         for s in np.unique(res["segmento"])]}
    if detallado:
        k = np.arange(0, len(res["t"]), 30)
        out["serie_cada_30"] = [{"t_s": float(res["t"][i]), "phi_deg": float(res["phi"][i]), "e_deg": float(res["e"][i]),
                                 "contraste_p50_db": float(p50[i]), "dif_deg": float(res["dif_deg"][i])} for i in k]
    return out


def _salida_trabajo(t, detallado: bool) -> SalidaTrabajo:
    import time

    res = None
    if t.estado == "completado":
        res = _resumen_trayectoria(t.resultado, detallado)
    return SalidaTrabajo(
        supuestos=[SUP_PISTON + " para cada unidad", SUP_SIN_ACOPLAMIENTO,
                   "cada instante es el régimen estacionario de su dirección", SUP_SIMULADO],
        validez=["trayectoria de examples/matriz_8x8.json (1080 instantes a 30 cuadros/s)"],
        procedencia={"configuracion": "examples/matriz_8x8.json de AcousticBeamforming",
                     "sigma_bl": _prov_sigma_bl(30.6), "publicado": "results/matriz_8x8/resumen.json (a 1000 Hz)"},
        semilla=SEMILLA_PUBLICADA, advertencias=[], id_trabajo=t.id, estado=t.estado,
        progreso={"hechos": t.hechos, "total": t.total}, segundos=float((t.fin or time.time()) - t.inicio),
        caduca_s_tras_terminar=VIDA_S, resultado=res, error=t.error)


def iniciar_trayectoria(
    f_hz: Annotated[Literal[125, 160, 200, 250, 315, 400, 500, 630, 800, 1000, 1250, 1600, 2000, 2500, 3150, 4000],
                    Field(description="frecuencia [Hz]; la trayectoria publicada es a 1000")] = 1000,
) -> SalidaTrabajo:
    """Inicia en segundo plano el diseño y la evaluación de la matriz 8 × 8 en los 1080 instantes de la trayectoria
    publicada (barridos horizontal, vertical y diagonal). Devuelve un id_trabajo para eas_consultar_trabajo, que
    espera a que termine. Tarda ~15 s. Si ya hay uno en curso con la misma frecuencia, devuelve ese. Los trabajos
    viven en la memoria del servidor y caducan una hora después de terminar."""
    from acoustic_beamforming.matrix import trayectoria

    cfg, base = _cfg_matriz()
    params = {"f_hz": int(f_hz)}
    t = TRABAJOS.en_curso("trayectoria", params)
    if t is None:
        t = TRABAJOS.iniciar("trayectoria", params,
                             lambda prog: trayectoria({**cfg, "f_Hz": float(f_hz)}, base, progreso=prog,
                                                      matriz=_matriz(float(f_hz))))
    return _salida_trabajo(t, False)


def consultar_trabajo(
    id_trabajo: Annotated[str, Field(min_length=32, max_length=32, pattern="^[0-9a-f]{32}$",
                                     description="id devuelto por eas_iniciar_trayectoria")],
    esperar_s: Annotated[int, Field(ge=0, le=60, description="segundos que la consulta espera a que el trabajo "
                                                            "termine antes de responder; responde antes si termina. "
                                                            "0 = responder ya")] = 30,
    response_format: FormatoRespuesta = "conciso",
) -> SalidaTrabajo:
    """Consulta un trabajo: estado (en_curso, completado, fallido) y progreso; al completarse, el resumen de la
    trayectoria (contraste y error de dirección por segmento con su nombre; con 'detallado', una muestra cada 30
    instantes). Por defecto espera hasta 30 s a que termine, así que una o dos consultas bastan: no hace falta
    sondear seguido."""
    t = TRABAJOS.obtener(id_trabajo)
    if t is None:
        raise _err(f"No existe el trabajo '{id_trabajo}' o ya caducó (se conservan {VIDA_S / 3600:g} h tras terminar; "
                   "se pierden si el servidor se reinicia). Inicia otro con eas_iniciar_trayectoria.")
    t.esperar(float(esperar_s))
    return _salida_trabajo(t, response_format == "detallado")


# ---------------------------------------------------------------- 7. resultados publicados y supuestos

Tema = Literal["supuestos", "caja_cerrada", "arreglo_lineal", "fir", "matriz_8x8", "matriz_capitulos"]


def _supuestos_md() -> dict:
    p = ES_ROOT / "docs" / "supuestos.md"
    if not p.exists():
        raise _err("No encuentro docs/supuestos.md: instala ElectroacousticSimulator en modo editable desde su "
                   "repositorio.")
    filas, secc, listas = [], None, {}
    for ln in p.read_text(encoding="utf-8").splitlines():
        if ln.startswith("## "):
            secc = ln[3:].strip()
        elif ln.startswith("| ") and not ln.startswith("| Modelo") and not ln.startswith("|---"):
            c = [x.strip() for x in ln.strip("|").split("|")]
            filas.append({"modelo": c[0], "vale_cuando": c[1], "referencia": c[2]})
        elif ln.startswith("- ") and secc:
            listas.setdefault(secc, []).append(ln[2:].strip())
        elif ln.startswith("  ") and secc and listas.get(secc):
            listas[secc][-1] += " " + ln.strip()
    return {"modelos": filas, **listas}


def consultar_resultados(
    tema: Annotated[Tema, Field(description="'supuestos': supuestos, bloqueos y datos de fabricante; 'caja_cerrada': "
                                            "alineación por profundidad (ASM); 'arreglo_lineal', 'fir': ejemplos "
                                            "publicados de ABF; 'matriz_8x8': trayectoria publicada; "
                                            "'matriz_capitulos': casos explicativos de la matriz")],
    response_format: FormatoRespuesta = "conciso",
) -> SalidaResultados:
    """Lee resultados publicados (JSON versionados en AcousticSourceModeling y AcousticBeamforming) o los supuestos
    del simulador, sin recalcular. Úsala para citar cifras de referencia o para comparar con un cálculo propio."""
    det = response_format == "detallado"
    adv: list[str] = []
    if tema == "supuestos":
        datos, root, rel = _supuestos_md(), ES_ROOT, "docs/supuestos.md"
        sup = ["texto de la documentación del simulador"]
    elif tema == "caja_cerrada":
        root, rel = _asm_root(), "docs/resultados/caja_cerrada.json"
        j = json.loads((root / rel).read_text(encoding="utf-8"))
        uni = [{k: u[k] for k in ("lado_m", "profundidad_m", "forro", "volumen_aire_l", "fc_hz", "qtc", "rizado_db",
                                  "primer_modo_axial_hz")} for u in j["unidad"] if det or (u["lado_m"] == 0.089 and u["forro"])]
        datos = {"unidad": uni, "referencia_pantalla": {"fs_hz": j["fs_hz"], "qts": j["qts"], "vas_l": j["vas_l"]}}
        if det and "matriz" in j:
            datos["matriz"] = j["matriz"] if len(json.dumps(j["matriz"])) < 20000 else "omitido por tamaño"
        sup = list(j["supuestos"])
    elif tema in ("arreglo_lineal", "fir"):
        root = _abf_root()
        rel = "results/diseno_pc68/diseno.json" if tema == "arreglo_lineal" else "results/fir_pc68/fir.json"
        j = json.loads((root / rel).read_text(encoding="utf-8"))
        sup = list(j.get("assumptions", []))
        adv = list(j.get("warnings", []))
        if tema == "arreglo_lineal":
            filas = [{"f_hz": p["f_Hz"], "contraste_p50_db": p["actual"]["AC_dB"]["p50"],
                      "tension_a_objetivo_v": p["at_target"]["voltage_max_rms"]} for p in j["performance"]]
            datos = {"metodo": j["method"], "presion_objetivo_pa": j["target_pa"], "geometria": j["geometry"],
                     "bandas": filas if det else [x for x in filas if x["f_hz"] in BANDAS_CONCISAS_HZ],
                     "banco": j.get("bank")}
        else:
            datos = {"fir": j["fir"], "entrada_maxima": j["max_input"], "check_summary": j["check_summary"],
                     "eq_desde_hz": j["eq"]["low_hz"],
                     "tercios": [{"f_hz": t["fc_Hz"], "contraste_p50_db": t["AC_dB"]["p50"]} for t in j["third_octaves"]]
                     if det else None}
    elif tema == "matriz_8x8":
        root, rel = _abf_root(), "results/matriz_8x8/resumen.json"
        j = json.loads((root / rel).read_text(encoding="utf-8"))
        datos = {k: j[k] for k in ("n_instantes", "n_arreglos_evaluacion", "ganancia_1kHz", "contraste_p50_dB",
                                   "contraste_p5_min_dB", "dif_deg", "banco_sha256", "convencion")}
        if det:
            datos["configuracion"] = j["configuracion"]
        sup = [j["nota"]]
    else:
        root, rel = _abf_root(), "results/matriz_capitulos/resumen.json"
        j = json.loads((root / rel).read_text(encoding="utf-8"))
        casos = j["casos"]
        datos = {"direccion": j["configuracion"]["direccion"], "rejilla": casos["rejilla"],
                 "casos": {k: ({kk: v[kk] for kk in ("contraste_dB", "excursion_p95_mm", "supera_xmax", "pico")
                                if kk in v} if not det else v) for k, v in casos.items() if k != "rejilla"}}
        sup = [j["nota"]]
    return SalidaResultados(supuestos=sup, validez=["los de cada resultado publicado; ver 'supuestos'"],
                            procedencia={"archivo": f"{root.name}/{rel}"}, semilla=None, advertencias=adv, tema=tema,
                            archivo=f"{root.name}/{rel}", commit=_git(root), datos=datos)
