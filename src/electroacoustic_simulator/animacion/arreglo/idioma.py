"""Idioma de los textos en pantalla: español (por defecto) o inglés.

Solo cambia el texto y el separador decimal (coma en español, punto en inglés); las cifras son las mismas en
los dos idiomas (tests/test_animacion_arreglo.py compara los dos manifiestos). Se fija una vez, antes de preparar
el contenido: ``fijar("en")``.
"""

from __future__ import annotations

IDIOMAS = ("es", "en")
ACTUAL = "es"


def fijar(idioma: str) -> None:
    global ACTUAL
    if idioma not in IDIOMAS:
        raise ValueError(f"idioma no soportado: {idioma!r} (use {', '.join(IDIOMAS)})")
    ACTUAL = idioma


def tr(es: str, en: str) -> str:
    """Texto en el idioma actual."""
    return en if ACTUAL == "en" else es


def num(x: float, nd: int = 1) -> str:
    """Número con ``nd`` decimales, signo menos tipográfico y separador decimal del idioma."""
    s = f"{x:.{nd}f}".replace("-", "−")
    return s.replace(".", ",") if ACTUAL == "es" else s


def sufijo() -> str:
    """Sufijo de los archivos de salida: '' en español, '_en' en inglés."""
    return "" if ACTUAL == "es" else f"_{ACTUAL}"
