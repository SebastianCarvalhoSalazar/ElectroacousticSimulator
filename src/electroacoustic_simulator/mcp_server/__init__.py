"""Servidor MCP del simulador: un segundo adaptador sobre los mismos servicios que usa la app.

Necesita el extra ``[mcp]`` y AcousticSourceModeling y AcousticBeamforming instalados en modo editable desde sus
repositorios (los bancos, configuraciones y resultados publicados no van en los paquetes). No importa Streamlit ni
Plotly. Transporte stdio; los registros van solo a stderr (stdout es del protocolo).

Ejecutar: ``electroacoustic-sim-mcp`` o ``python -m electroacoustic_simulator.mcp_server``.
"""

from __future__ import annotations

import logging
import sys
from typing import Any

from .. import __version__

PREFIJO = "eas_"

INSTRUCCIONES = (
    "Simulador electroacústico de altavoces pequeños, arreglos lineales con filtros robustos a la dispersión entre "
    "unidades, filtros FIR y una matriz plana 8 × 8 que dirige el haz. Todo es simulación con modelos de parámetros "
    "concentrados y pistones en pantalla; cada respuesta trae supuestos, rango de validez, procedencia de los "
    "parámetros y semilla: cítalos y no presentes un resultado como medido. σ_Bl = 30,6 % es una decisión de diseño "
    "del autor, no una dispersión medida. Para cifras publicadas usa eas_consultar_resultados; la trayectoria de "
    "1080 instantes se calcula en segundo plano con eas_iniciar_trayectoria y eas_consultar_trabajo."
)

# (nombre, función, título, solo_lectura, idempotente): este orden es el de tools/list.
_TABLA = (
    ("simular_altavoz", "Simular un altavoz", True, True),
    ("generar_banco", "Generar el banco Monte Carlo", True, True),
    ("disenar_arreglo", "Diseñar el arreglo lineal robusto", True, True),
    ("disenar_fir", "Diseñar los filtros FIR robustos", True, True),
    ("disenar_matriz", "Diseñar la matriz 8 × 8 para una dirección", True, True),
    ("iniciar_trayectoria", "Iniciar la trayectoria de la matriz (trabajo)", False, False),
    ("consultar_trabajo", "Consultar un trabajo", True, True),
    ("consultar_resultados", "Consultar resultados publicados y supuestos", True, True),
)


def lista_herramientas() -> list:
    """Las herramientas con esquema de entrada estricto (``additionalProperties: false``), en orden fijo."""
    import importlib

    from mcp.server.mcpserver.tools import Tool
    from mcp_types import ToolAnnotations

    h = importlib.import_module(__name__ + ".herramientas")

    out = []
    for nombre, titulo, lectura, idem in _TABLA:
        t = Tool.from_function(getattr(h, nombre), name=PREFIJO + nombre, title=titulo, structured_output=True,
                               annotations=ToolAnnotations(title=titulo, read_only_hint=lectura,
                                                           destructive_hint=False, idempotent_hint=idem,
                                                           open_world_hint=False))
        t.parameters["additionalProperties"] = False
        out.append(t)
    return out


class ArgumentosEstrictos:
    """Rechaza con ``isError`` los argumentos que no están en el esquema: el SDK los ignora en silencio."""

    def __init__(self, tools: list) -> None:
        self.props = {t.name: set(t.parameters.get("properties", {})) for t in tools}

    async def __call__(self, ctx: Any, call_next: Any) -> Any:
        if ctx.method == "tools/call" and isinstance(ctx.params, dict):
            nombre, args = ctx.params.get("name"), ctx.params.get("arguments") or {}
            props = self.props.get(nombre)
            if props is not None and isinstance(args, dict) and (extra := sorted(set(args) - props)):
                from mcp_types import CallToolResult, TextContent

                msg = (f"Argumentos desconocidos para {nombre}: {extra}. Los válidos son: {sorted(props)}. Quita los "
                       "desconocidos o corrige su nombre.")
                return CallToolResult(content=[TextContent(type="text", text=msg)], is_error=True)
        return await call_next(ctx)


def build_server():
    from mcp.server import MCPServer

    tools = lista_herramientas()
    return MCPServer(name="electroacoustic-simulator", title="ElectroacousticSimulator", version=__version__,
                     instructions=INSTRUCCIONES, tools=tools, middleware=[ArgumentosEstrictos(tools)],
                     log_level="WARNING")


def main() -> int:
    try:
        import mcp  # noqa: F401
    except ImportError:
        print('Falta el SDK de MCP: instala el servidor con  python -m pip install -e ".[mcp]"', file=sys.stderr)
        return 2
    logging.basicConfig(stream=sys.stderr, level=logging.WARNING)
    build_server().run("stdio")
    return 0
