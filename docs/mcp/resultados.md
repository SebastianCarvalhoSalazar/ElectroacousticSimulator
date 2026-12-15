# Servidor MCP: resultados de la validación

Estado de los criterios de aceptación de [`plan.md`](plan.md), con la evidencia de cada uno. Fecha: 2026-12-15.
Todo lo que el servidor calcula es simulación; aquí se valida que el servidor reproduce los servicios y lo publicado,
no la física (eso lo validan AcousticSourceModeling y AcousticBeamforming).

| Criterio | Estado | Evidencia |
|---|---|---|
| A0 Línea base | cumplido | [`linea_base.json`](linea_base.json): ASM 142, ABF 86 y ES 99 pruebas en verde antes de cambiar nada |
| A1 Paridad de la matriz tras moverla | cumplido | ABF `tests/test_matriz_direccion.py::test_full_trajectory_parity` (1080 instantes, tolerancias fijadas antes del cambio) y `tests/test_matrix.py`; diferencia máxima con lo publicado: 0,0 en todas las claves |
| A2 Sin duplicación | cumplido | `Matriz`, `medir`, `escalar` y compañía se definen solo en `acoustic_beamforming/matrix.py` (prueba en ABF `tests/test_matrix.py`) |
| A3 Extra `[mcp]` limpio | cumplido | venv nuevo con solo `[mcp,dev]` (sin Streamlit ni Plotly instalados): `test_extras.py`, `test_core.py` y `test_mcp.py`: 59 pasan y 1 se omite (figuras, del extra `[app]`) con Python 3.13; 58 y 1 con Python 3.10, antes de añadir la prueba de la espera |
| A4 CI por extra | cumplido en local | trabajos `app` y `mcp` en `.github/workflows/tests.yml`; la CI remota no ha corrido (ramas sin publicar, y depende de la etiqueta `v0.2.0` de ABF) |
| A5 Paridad de cada herramienta | cumplido | `tests/test_mcp.py`: caja (rel 1e-6), banco (rel 1e-6), diseño con y sin Xmax (1e-6), FIR (1e-4), matriz a 250, 1000 y 3150 Hz con su lóbulo de rejilla (1e-6) y resumen de la trayectoria (1e-6) |
| A6 Contrato | cumplido | `tests/test_mcp.py`: 39 pruebas en verde; suite completa de ES, 140 (orden de `tools/list`, esquemas estrictos, valores por defecto, `outputSchema`, errores, stdio) |
| A7 Inspector | cumplido | [`inspector.json`](inspector.json): `tools/list --strict` sin hallazgos (código 0); una llamada por herramienta |
| A8 Tiempos | cumplido | [`tiempos.json`](tiempos.json): sobrecoste entre −0,03 y +0,02 s (límite: 10 % + 50 ms) |
| A9 Evaluación con agente | hecho | 10 preguntas: 9/10; 3 reservadas: 3/3 (ver abajo) |

## Desviaciones y decisiones

- **Tasks.** El SDK de Python 2.3 no implementa la extensión `io.modelcontextprotocol/tasks` (solo el mecanismo
  genérico de extensiones). La trayectoria usa un par iniciar/consultar con ids UUID v4 emitidos por el servidor,
  en memoria, que caducan 1 h después de terminar y se pierden si el servidor se reinicia.
- **Argumentos desconocidos.** El SDK los ignora en silencio. El servidor publica `additionalProperties: false` y un
  middleware los rechaza con `isError` y la lista de argumentos válidos.
- **Herramienta inexistente.** El SDK responde con `isError` («Unknown tool»), no con el error de protocolo −32602
  de la especificación 2026-07-28. No se corrige en el servidor: es del SDK.
- **Lóbulos de rejilla.** `steering.grating_lobe_deg` vale en el plano del barrido (e = 0). El servidor los calcula
  en cosenos directores para la red cuadrada 8 × 8 (u = u0 + m·λ/d, visibles si u_x² + u_z² ≤ 1), que se reduce a esa
  fórmula en cada plano (prueba `test_grating_lobes_reduce_to_library_formulas_in_each_plane`) y reproduce el caso
  publicado a 3150 Hz.

## Evaluación con agente

Arnés: [`scripts/mcp_evaluacion.py`](../../scripts/mcp_evaluacion.py). Preguntas y tolerancias en
[`evaluacion/preguntas.json`](evaluacion/preguntas.json), fijadas antes de correr; respuestas esperadas en
[`evaluacion/referencias.json`](evaluacion/referencias.json), calculadas con las mismas funciones del servidor.
Agente: el CLI de Claude Code (`claude -p`), modelo predeterminado de la cuenta, solo con las herramientas de este
servidor. Una corrida por pregunta.

| Conjunto | Precisión | Llamadas | Con error | Tokens de entrada | Tokens de salida |
|---|---|---|---|---|---|
| Evaluación, antes de la espera en la consulta ([v1](evaluacion/resultados_evaluacion_v1.json)) | 9/10 | 39 | 0 | 817 663 | 11 600 |
| Evaluación, con la espera ([actual](evaluacion/resultados_evaluacion.json)) | 9/10 | 17 | 0 | 340 947 | 9 539 |
| Reservadas ([resultados](evaluacion/resultados_reservada.json)) | 3/3 | 3 | 0 | 95 439 | 3 233 |

- **Hallazgo y corrección.** En E8 (trayectoria) el agente consultó el trabajo 23 veces seguidas (24 llamadas,
  ~523 000 tokens de entrada, 15 veces más que las demás preguntas). `eas_consultar_trabajo` espera ahora a que el
  trabajo termine (hasta 30 s por defecto). Al repetir E8: 2 llamadas y 46 221 tokens. Solo se repitió E8; las otras
  nueve no usan trabajos.
- **E8 sigue calificada como incorrecta**, por la tolerancia fijada antes (1e-3) y la forma de la pregunta, no por las
  herramientas: el agente dio el segmento como índice (1, que es «Barrido horizontal») y redondeó 4,3565° a 4,36 y
  14,8130 dB a 14,81. La tolerancia no se aflojó.
- **Corridas no válidas.** En la primera corrida, 6 preguntas no llegaron a ejecutarse porque la cuenta agotó su
  límite de uso. El arnés las marca ahora como «no ejecutadas» (fuera de la precisión) y se repitieron.
- Las preguntas reservadas no se usaron para ajustar descripciones; se corrieron una vez, después del último cambio.
