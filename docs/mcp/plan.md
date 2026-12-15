# Plan: servidor MCP de ElectroacousticSimulator

Ramas: `claude/mcp-servidor` en AcousticBeamforming (ABF) y en ElectroacousticSimulator (ES), creadas desde
`master` (ABF 117cce5, ES afe5676). AcousticSourceModeling (ASM) no cambia (master e473bde). Un commit por paso;
sin push ni merge sin autorización.

## Fuentes leídas (15-12-2026)

| Fuente | Qué se toma |
|---|---|
| Especificación MCP 2026-07-28, `server/tools` | `inputSchema` JSON Schema 2020-12 (`additionalProperties: false` para objetos estrictos); `outputSchema` + `structuredContent`, con el JSON serializado también en un bloque de texto; errores de ejecución con `isError: true` y mensajes accionables; orden determinista en `tools/list` (SHOULD); anotaciones no confiables salvo servidor de confianza; asas de estado explícitas emitidas por el servidor, opacas, con vida declarada y error claro si caducan |
| Changelog 2026-07-28 | Protocolo sin estado ni `initialize`; `server/discover`; Tasks pasa a la extensión `io.modelcontextprotocol/tasks`; Logging queda obsoleto: registrar por `stderr` (stdio) |
| Extensión Tasks (resumen oficial) | `CreateTaskResult` con `resultType: "task"`, `tasks/get`, `tasks/update`, `tasks/cancel`; solo si el cliente declara la extensión |
| Anthropic, «Writing effective tools for agents» (11-09-2025) | Pocas herramientas por flujo completo; prefijo común; `response_format` conciso/detallado; respuestas resumidas; errores que guían; evaluación con tareas realistas de varios pasos, conjunto reservado, y métricas de precisión, llamadas, tokens, tiempo y errores |
| SDK `mcp` 2.3.0 instalado (código y docstrings) | `MCPServer`, `@tool(annotations=..., structured_output=...)`, `ToolError` → `isError`, `Client(server)` en memoria, registros con `RichHandler(stderr=True)`; `tools/list` en orden de registro. **No implementa la extensión Tasks** (solo el mecanismo genérico `Extension`): se usa un par iniciar/consultar trabajo |

Comprobado en el SDK: los esquemas generados no llevan `additionalProperties: false` y los argumentos
desconocidos se ignoran sin error. Se corrige en el servidor (ver Fase 3).

## Pasos

**Fase 0, línea base.** Pruebas de ASM, ABF y ES; versiones (Python, numpy, scipy, SDK, commits); cifras de
referencia de los JSON publicados que usará el MCP; tiempos de cada servicio. Salida: `docs/mcp/linea_base.json`.

**Fase 1 (ABF).** Nuevo módulo público `acoustic_beamforming.matrix` con `Matriz` (sin cambios de cálculo) y las
métricas por diseño que hoy viven en `experiments/matriz_capitulos.py` (`medir`, `escalar`, ancho a −3 dB, nivel en
una dirección), porque el MCP necesita Xmax y lóbulos de rejilla y copiarlas en ES duplicaría código. Los dos
scripts importan desde la librería. Versión 0.2.0 y etiqueta local `v0.2.0` (se publica solo con autorización).

**Fase 2 (ES).** `streamlit` y `plotly` pasan al extra `[app]`; nuevo extra `[mcp]` (`mcp>=2.3,<3`). Los servicios
(`presets`, `loudspeaker`, `array`, `tube103`) no importan la interfaz. Comprobación en un entorno virtual limpio
con solo `[mcp]`. README, instalación, `electroacoustic-sim` (mensaje si falta `[app]`) y CI con un trabajo por
extra.

**Fase 3 (ES).** `electroacoustic_simulator.mcp`, segundo adaptador sobre los mismos servicios. Herramientas
(prefijo `eas_`): simular altavoz; generar banco; diseñar arreglo lineal; diseñar FIR; diseñar la matriz 8×8 para
una dirección; iniciar trayectoria y consultar trabajo; consultar resultados publicados y supuestos.

## Criterios de aceptación

| # | Criterio | Medida |
|---|---|---|
| A0 | Línea base registrada | ASM, ABF y ES pasan; JSON con versiones, cifras y tiempos |
| A1 | Paridad de la matriz tras mover el código | Trayectoria completa (1080 instantes) contra `results/matriz_8x8/direcciones.npz` con las tolerancias ya fijadas en `tests/test_matriz_direccion.py`: ángulos `atol 1e-9`, `q` `rtol 1e-6`, contraste `atol 1e-6 dB`, `p_brillante` `rtol 1e-6`, `dif_deg` `atol 1e-6`; `matriz_capitulos` con las de `tests/test_matriz_capitulos.py`. Además se registra la diferencia máxima (se espera 0: el cálculo no cambia) |
| A2 | Sin duplicación | `Matriz`, `medir` y `escalar` se definen una sola vez (búsqueda en el repo) |
| A3 | Extra `[mcp]` limpio | En un venv nuevo con solo `[mcp]`: importar servicios y servidor deja `streamlit` y `plotly` fuera de `sys.modules` |
| A4 | CI por extra | Un trabajo `app` y uno `mcp`; los dos verdes en local con los mismos comandos |
| A5 | Paridad de cada herramienta | Con los argumentos publicados, el MCP reproduce los JSON publicados con las tolerancias de las pruebas existentes de ES (`test_core.py`) y de ABF |
| A6 | Contrato del MCP | Cliente en memoria: `tools/list` estable entre llamadas; cada `inputSchema` con `additionalProperties: false`, unidades y rangos; cada `structuredContent` valida contra su `outputSchema` e incluye supuestos, validez, procedencia y semilla; argumentos desconocidos, fuera de rango o trabajos inexistentes dan `isError` con mensaje accionable; nada escrito en `stdout` salvo el protocolo |
| A7 | Inspector | `tools/list --strict` sin hallazgos de severidad error; una llamada de cada herramienta |
| A8 | Tiempos | Sobrecoste del MCP frente al servicio directo ≤ 10 % + 50 ms por llamada |
| A9 | Evaluación con agente | ~10 preguntas de varios pasos con respuesta verificable + 3 reservadas; precisión, llamadas, tokens y errores registrados |

## Riesgos

| Riesgo | Mitigación |
|---|---|
| La trayectoria completa tarda minutos | Trabajo en segundo plano con identificador opaco emitido por el servidor, vida declarada y error si caduca |
| El SDK 2.x no hace estrictos los esquemas | `additionalProperties: false` en el esquema publicado y rechazo explícito de argumentos desconocidos |
| Los datos publicados no van en los paquetes | El MCP, como la app, requiere ASM y ABF instalados en modo editable desde sus repositorios; se informa si faltan |
| Fijar ABF a `v0.2.0` rompe la CI de ES hasta publicar la etiqueta | La etiqueta y el push se piden antes de cerrar |
| Respuestas grandes (FIR de 16 × 2048) | Resúmenes por defecto; arreglos solo en `detailed` y acotados |
| Presentar simulaciones como medidas | Cada respuesta declara supuestos, validez y procedencia; σ_Bl = 30,6 % es decisión de diseño, sin medición |
| La evaluación con agente necesita un modelo | Se usa la CLI de Claude Code si está disponible; si no, queda como no verificada |
