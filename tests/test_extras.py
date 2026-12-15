"""Los servicios de simulación no cargan la interfaz: con solo el extra [mcp] no hacen falta Streamlit ni Plotly."""

import json
import subprocess
import sys

SERVICIOS = ["electroacoustic_simulator", "electroacoustic_simulator.presets", "electroacoustic_simulator.loudspeaker",
             "electroacoustic_simulator.array", "electroacoustic_simulator.tube103"]
MCP = ["electroacoustic_simulator.mcp_server", "electroacoustic_simulator.mcp_server.herramientas"]
INTERFAZ = ("streamlit", "plotly")


def _cargados(modulos: list[str]) -> list[str]:
    code = ("import importlib, json, sys\n"
            f"for m in {modulos!r}:\n    importlib.import_module(m)\n"
            f"print(json.dumps(sorted({{n.split('.')[0] for n in sys.modules}} & set({INTERFAZ!r}))))")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    return json.loads(out.stdout.strip().splitlines()[-1])


def test_services_do_not_import_the_interface():
    assert _cargados(SERVICIOS) == []


def test_mcp_server_does_not_import_the_interface():
    """El servidor MCP es otro adaptador sobre los mismos servicios: tampoco carga Streamlit ni Plotly."""
    import pytest

    pytest.importorskip("mcp", reason="el servidor MCP es del extra [mcp]")
    assert _cargados([*MCP, "mcp.server"]) == []
