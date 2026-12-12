"""Datos y física de la animación de la matriz 8 × 8: todo sale de lo publicado en AcousticBeamforming.

Se leen, al ejecutarse, desde la raíz del repositorio AcousticBeamforming (instalación editable):

- ``examples/matriz_8x8.json`` y ``results/matriz_8x8/{direcciones.npz, resumen.json}``: la trayectoria del haz
  (filtros q por cuadro, contraste de los 80 arreglos de evaluación, máximo simulado, nivel de la zona brillante);
- ``examples/matriz_capitulos.json`` y ``results/matriz_capitulos/{casos.npz, resumen.json}``: los casos que
  explican el problema (pistón solo, en fase, retardo y suma, PM robusto a 250/1000/3150 Hz, PM sin robustez);
- el banco ``pc68_sigma_bl_306_n64.npz``: ganancias g = U/U_nominal del arreglo dibujado, radio, aire, σ.

La velocidad de volumen de cada unidad es U = g·q (g = 1 para «unidades idénticas»). Los campos se calculan con
``propagation.baffled_piston`` (pistón en pantalla infinita, campo lejano de cada pistón, sin acoplamiento mutuo):

- **planos**: presión instantánea Re{p·e^{jωt}}·r/R / p_b en dos semiplanos que contienen el eje del haz u0
  (uno con la horizontal perpendicular a u0, otro con la «vertical» perpendicular a ambos), a escala real (R = 3 m);
- **cúpula**: nivel 20·log10(|p|/p_b) a R = 3 m en el hemisferio frontal (rejilla de 1° en φ y e);
- **conos**: Re{U·e^{jωt}} / máx|U|.

p_b es el nivel RMS de la zona brillante de control (casquete de la configuración) con las U dibujadas.

Convención de ángulos (``acoustic_beamforming.steering``): φ > 0 hacia la derecha de quien mira la matriz de frente
(−x del modelo), e > 0 hacia arriba.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import acoustic_beamforming
import numpy as np
from acoustic_beamforming.propagation import baffled_piston
from acoustic_beamforming.sources import load_source_bank
from acoustic_beamforming.steering import angle_between_deg, bright_cap, direction

ABF_ROOT = Path(acoustic_beamforming.__file__).resolve().parents[2]
CONFIG = ABF_ROOT / "examples" / "matriz_8x8.json"
RESULTADOS = ABF_ROOT / "results" / "matriz_8x8"
CONFIG_CAP = ABF_ROOT / "examples" / "matriz_capitulos.json"
RESULTADOS_CAP = ABF_ROOT / "results" / "matriz_capitulos"

CICLO_S = 1.0  # cámara lenta: un ciclo de la frecuencia mostrada dura 1 s de video
# El campo se dibuja solo a ≥ 15 cm de cualquier altavoz (5,8·a): ahí la fórmula de campo lejano de cada pistón
# (``baffled_piston``) difiere de la integral de Rayleigh en ≤ 0,07 dB y ≤ 3,7° hasta 3150 Hz (docs/animacion_matriz.md).
D_MIN_ALTAVOZ = 0.15
BORDE_SUAVE = 0.02  # m: la opacidad sube de 0 a 1 entre 15 y 17 cm (dato válido en toda la franja)
DB_MIN, DB_MAX = -30.0, 3.0  # escala de color del nivel (dB respecto de la zona brillante)
CAMPO_LIM = 2.0  # escala de color de la presión instantánea (× r/R, relativa a la zona brillante)
PASO_RADIAL = (0.01, 0.025, 0.9)  # m entre anillos de los semiplanos: fino hasta 0,9 m del centro, luego grueso
N_ANGULOS = 481  # radios del semicírculo


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def procedencia() -> dict:
    """Commit de AcousticBeamforming del que salen los resultados (y si su árbol está limpio)."""
    def git(*args):
        try:
            return subprocess.run(["git", "-C", str(ABF_ROOT), *args], capture_output=True, text=True,
                                  check=True).stdout.strip()
        except (OSError, subprocess.CalledProcessError):
            return None
    estado = git("status", "--porcelain", "--", "results", "examples", "data", "src")
    return {"acoustic_beamforming_commit": git("rev-parse", "HEAD"),
            "acoustic_beamforming_limpio": None if estado is None else estado == ""}


def ejes_planos(u0):
    """(a, b): a = horizontal ⟂ u0; b = a × u0 (hacia arriba). Los planos son {u0, a} y {u0, b}."""
    u0 = np.asarray(u0, float)
    a = np.cross(u0, [0, 0, 1.0])
    a = a / np.linalg.norm(a)
    return a, np.cross(a, u0)


def _radios(R):
    fino, grueso, r0 = PASO_RADIAL
    return np.unique(np.concatenate([np.arange(0, r0, fino), np.arange(r0, R, grueso), [R]]))


def rejilla_plano(u0, eje, R, pos=None):
    """Semidisco {ρ(cos ψ·u0 + sin ψ·eje)}, ρ ≤ R, del lado y ≥ 0 de la pantalla, en rejilla polar (borde exterior
    y diámetro exactos, sin escalones). Devuelve (ρ, ψ, P [n_ρ, n_ψ, 3], válido, opacidad).

    Válido: a ≥ ``D_MIN_ALTAVOZ`` de todas las fuentes ``pos`` (por defecto, el centro). La opacidad sube de 0 a 1
    entre ``D_MIN_ALTAVOZ`` y ``D_MIN_ALTAVOZ + BORDE_SUAVE``, siempre sobre puntos válidos."""
    u0, eje = np.asarray(u0, float), np.asarray(eje, float)
    # y(ψ) = ρ·A·cos(ψ − α), con α = atan2(eje_y, u0_y): y ≥ 0 en ψ ∈ [α − π/2, α + π/2]
    psi0 = np.arctan2(eje[1], u0[1]) - np.pi / 2
    rho = _radios(R)
    psi = psi0 + np.linspace(0, np.pi, N_ANGULOS)
    Rh, Ps = np.meshgrid(rho, psi, indexing="ij")
    P = Rh[..., None] * (np.cos(Ps)[..., None] * u0 + np.sin(Ps)[..., None] * eje)
    P[..., 1] = np.maximum(P[..., 1], 0.0)  # redondeo en el diámetro
    fuentes = np.zeros((1, 3)) if pos is None else np.asarray(pos, float)
    flat = P.reshape(-1, 3)
    dmin = np.full(len(flat), np.inf)
    for x in fuentes:
        dmin = np.minimum(dmin, np.linalg.norm(flat - x, axis=1))
    dmin = dmin.reshape(P.shape[:2])
    ok = dmin >= D_MIN_ALTAVOZ
    t = np.clip((dmin - D_MIN_ALTAVOZ) / BORDE_SUAVE, 0, 1)
    return Rh, Ps, P, ok, np.where(ok, t * t * (3 - 2 * t), 0.0)


@dataclass
class Estado:
    """Lo necesario para dibujar un instante: fuentes, velocidades, frecuencia, dirección pedida."""

    clave: str  # identifica el juego de filtros (para cachés)
    f: float
    pos: np.ndarray  # [n, 3]
    U: np.ndarray  # [n] velocidad de volumen dibujada (m³/s)
    u0: np.ndarray  # dirección pedida (o de referencia)
    phi: float
    e: float
    umax: float  # máx|U| de referencia para el color de los conos
    extra: dict = field(default_factory=dict)


class Fisica:
    """Banco, aire, zonas y cachés de propagación por frecuencia y geometría."""

    def __init__(self, cfg: dict, bank_path: Path):
        self.cfg = cfg
        self.bank = load_source_bank(bank_path)
        air = self.bank.metadata["air"]
        self.c, self.rho, self.radius = float(air["c"]), float(air["rho"]), self.bank.radius
        self.R = float(cfg["distancia_m"])
        paso = float(cfg["mapa"]["paso_deg"])
        self.map_phi = np.arange(-90, 90 + 1e-9, paso)
        self.map_e = np.arange(-90, 90 + 1e-9, paso)
        P, E = np.meshgrid(self.map_phi, self.map_e)
        self.map_u = direction(P, E)  # [n_e, n_phi, 3]
        self._hmap, self._hplano = {}, {}

    def g(self, f: float, arreglo: int):
        return self.bank.gains[arreglo, :, self.bank.freq_index(f)]

    def H(self, pos, rec, f):
        return baffled_piston(pos, rec, f, self.radius, c=self.c, rho=self.rho)

    def H_map(self, pos, f):
        k = (len(pos), float(f))
        if k not in self._hmap:
            self._hmap[k] = self.H(pos, self.R * self.map_u.reshape(-1, 3), f)
        return self._hmap[k]

    def pb(self, est: Estado) -> float:
        b = self.cfg["brillante"]
        Hb = self.H(est.pos, self.R * bright_cap(est.u0, float(b["radio_anillo_deg"]), int(b["n_anillo"])), est.f)
        return float(np.sqrt(np.mean(np.abs(Hb @ est.U) ** 2)))

    def cupula(self, est: Estado, pb: float):
        """pmap complejo [n_e, n_phi] a R y nivel en dB respecto de pb."""
        pm = (self.H_map(est.pos, est.f) @ est.U).reshape(len(self.map_e), len(self.map_phi))
        return pm, 20 * np.log10(np.abs(pm) / pb + 1e-12)

    def plano(self, est: Estado, cual: int):
        """Geometría y H del semiplano ``cual`` (0: con la horizontal ⟂ u0; 1: con la vertical ⟂)."""
        k = (len(est.pos), float(est.f), tuple(np.round(est.u0, 12)), cual)
        if k not in self._hplano:
            eje = ejes_planos(est.u0)[cual]
            S, W, P, ok, A = rejilla_plano(est.u0, eje, self.R, est.pos)
            Hv = self.H(est.pos, P[ok], est.f)
            if len(self._hplano) > 24:
                self._hplano.clear()
            self._hplano[k] = (S, W, P, ok, A, Hv)
        return self._hplano[k]

    def campo_plano(self, est: Estado, cual: int, pb: float, t: float):
        """(P, Re{p e^{jωt}}·r/R/pb, opacidad) en el semiplano (NaN fuera del dominio)."""
        S, W, P, ok, A, Hv = self.plano(est, cual)
        fase = np.exp(1j * 2 * np.pi * t / CICLO_S)
        r = np.linalg.norm(P[ok], axis=1)
        Z = np.full(ok.shape, np.nan)
        Z[ok] = np.real((Hv @ est.U) * fase) * r / self.R / pb
        return P, Z, A

    def campo(self, est: Estado, t: float, planos: bool = True) -> dict:
        pb = self.pb(est)
        pm, db = self.cupula(est, pb)
        i, j = np.unravel_index(np.argmax(np.abs(pm)), pm.shape)
        c = dict(est=est, t=t, pb=pb, pmap=pm, dbm=db, pico=(float(self.map_phi[j]), float(self.map_e[i])),
                 vel=np.real(est.U * np.exp(1j * 2 * np.pi * t / CICLO_S)) / est.umax)
        if planos:
            c["planos"] = [self.campo_plano(est, k, pb, t) for k in (0, 1)]
        return c


class Datos:
    """Configuraciones y resultados publicados (trayectoria y casos), verificados contra el banco."""

    def __init__(self, config=CONFIG, resultados=RESULTADOS, config_cap=CONFIG_CAP, resultados_cap=RESULTADOS_CAP):
        self.cfg = cfg = json.loads(Path(config).read_text(encoding="utf-8"))
        self.resumen = json.loads((Path(resultados) / "resumen.json").read_text(encoding="utf-8"))
        self.r = dict(np.load(Path(resultados) / "direcciones.npz"))
        self.cfg_cap = json.loads(Path(config_cap).read_text(encoding="utf-8"))
        self.cap = json.loads((Path(resultados_cap) / "resumen.json").read_text(encoding="utf-8"))
        self.q_cap = dict(np.load(Path(resultados_cap) / "casos.npz"))
        self.bank_path = (Path(config).parent / cfg["banco"]).resolve()
        h = sha256(self.bank_path)
        if self.resumen["banco_sha256"] != h or self.cap["banco_sha256"] != h:
            raise ValueError("el banco no es el que usaron los resultados publicados (SHA-256 distinto)")
        if self.resumen["configuracion"] != cfg or self.cap["base"] != cfg:
            raise ValueError("la configuración no es la de los resultados publicados")
        if self.cap["configuracion"] != self.cfg_cap:
            raise ValueError("la configuración de los casos no es la de los resultados publicados")
        self.fis = Fisica(cfg, self.bank_path)
        self.f = float(cfg["f_Hz"])
        self.sigma_rel = self.fis.bank.metadata["sigma_rel"]
        ev0, ev1 = cfg["arreglos_evaluacion"]
        self.n_eval = ev1 - ev0
        self.k_dib = int(cfg["arreglo_dibujado"]) - ev0
        self.arreglo = int(cfg["arreglo_dibujado"])
        self.pos = self.r["posiciones"]
        self.R = float(cfg["distancia_m"])
        self.fps = float(cfg["fps"])
        self.n = len(self.r["t"])
        self.dur_tray = self.n / self.fps
        self.U_tray = self.r["q"] * self.fis.g(self.f, self.arreglo)
        self.umax_tray = float(np.abs(self.U_tray).max())
        self.u_cap = direction(self.cfg_cap["direccion"]["phi"], self.cfg_cap["direccion"]["e"])
        self.xmax_mm = float(self.cap["casos"]["robusto_1000"]["xmax_mm"])

    # ------------------------------------------------------------------ estados
    def estado_tray(self, k: int) -> Estado:
        r = self.r
        phi, e = float(r["phi"][k]), float(r["e"][k])
        return Estado(f"tray{k}", self.f, self.pos, self.U_tray[k], direction(phi, e), phi, e, self.umax_tray,
                      extra=dict(k=k, q=r["q"][k]))

    def orden_cambio(self) -> np.ndarray:
        """Orden (fijo, sin significado físico) en que las unidades pasan de idénticas a reales en la sección 5."""
        return np.random.default_rng(0).permutation(len(self.pos))

    def estado_caso(self, caso: str, nominal: bool = False, n_reales: int | None = None) -> Estado:
        """Caso publicado: «piston», «en_fase», «retardo_suma», «robusto_<f>», «sin_robustez».

        Velocidad dibujada U = g·q con las ganancias del arreglo dibujado; ``nominal`` usa g = 1 (unidades
        idénticas) y ``n_reales`` usa las ganancias reales solo en las ``n_reales`` primeras unidades de
        ``orden_cambio`` (g = 1 en las demás)."""
        q = self.q_cap[caso]
        if caso == "piston":
            f = float(self.cap["casos"]["piston"]["f_Hz"])
            return Estado(caso, f, np.zeros((1, 3)), q.astype(complex), self.u_cap, *self._ang(self.u_cap),
                          float(np.abs(q).max()), extra=dict(q=q))
        m = self.cap["casos"][caso]
        f = float(m["f_Hz"])
        u0 = direction(m.get("phi", self.cfg_cap["direccion"]["phi"]), m.get("e", self.cfg_cap["direccion"]["e"]))
        g = self.fis.g(f, self.arreglo)
        if nominal:
            n_reales = 0
        if n_reales is None:
            n_reales = len(self.pos)
        gm = np.ones(len(self.pos), complex)
        sel = self.orden_cambio()[:n_reales]
        gm[sel] = g[sel]
        U = q * gm
        clave = caso if n_reales == len(self.pos) else f"{caso}_reales{n_reales}"
        # color de los conos: la misma escala en todo el cambio (la del filtro con unidades reales)
        return Estado(clave, f, self.pos, U, u0, *self._ang(u0), float(np.abs(q * g).max()),
                      extra=dict(q=q, n_reales=n_reales))

    @staticmethod
    def _ang(u):
        return float(np.rad2deg(np.arctan2(-u[0], u[1]))), float(np.rad2deg(np.arcsin(np.clip(u[2], -1, 1))))

    def dif_deg(self, c) -> float:
        return float(angle_between_deg(direction(*c["pico"]), c["est"].u0))
