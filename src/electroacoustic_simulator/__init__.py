"""Simulador electroacústico: altavoz, tubo y arreglos, con visualizador (Streamlit) y servidor MCP.

Orquesta AcousticSourceModeling (modelos de altavoz y tubo) y AcousticBeamforming (diseño de
arreglos). No reimplementa la física: llama a esos paquetes. Los servicios (``presets``,
``loudspeaker``, ``array``, ``tube103``) no importan ninguna interfaz; el visualizador va en el
extra ``[app]`` y el servidor MCP en el extra ``[mcp]``.
"""

__version__ = "0.2.0"
