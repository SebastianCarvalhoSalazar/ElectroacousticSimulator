# Arquitectura

El simulador no implementa física propia: orquesta AcousticSourceModeling (ASM) y
AcousticBeamforming (ABF) y presenta sus resultados. Cada módulo del núcleo es una función pura
(datos → resultado), sin Streamlit ni Plotly, para poder probarla y reutilizarla fuera de la app.
Las dependencias de interfaz van en extras: `[app]` (Streamlit, Plotly) para el visualizador y
`[mcp]` (SDK de MCP 2.x) para el servidor MCP; `tests/test_extras.py` comprueba que importar los
servicios no carga Streamlit ni Plotly.

| Módulo | Responsabilidad | Usa |
|---|---|---|
| `datos_asm.py` | Ubica el clon de ASM (instalado en modo editable) y lee sus mediciones de la tesis con los lectores del paquete y rutas explícitas; esos archivos no vienen en el paquete | ASM: `load_rew_impedance`, `load_tube_measurement` |
| `presets.py` | Altavoces predefinidos con la procedencia de cada parámetro | ASM: `fit_free_air`; `datos_asm.pc68_free_air` |
| `loudspeaker.py` | Impedancia, presión en el eje, excursión y potencia; tubo opcional en la cara delantera y caja cerrada opcional en la trasera (con f_C, Q_TC y rizado) | ASM: `LoudspeakerSystem`, tubos, radiación, `ClosedBox` y `equivalent_alignment` (si la versión instalada los trae) |
| `tube103.py` | Tubo de 1,03 m con fuente de Thévenin medida, frente a la medición | ASM: validación del tubo de 1,03 m |
| `array.py` | Banco de fuentes → diseño de filtros → mapa de campo | ASM: `generate_source_bank`; ABF: `load_source_bank`, `design_array`, `baffled_piston` |
| `plots.py` | Figuras Plotly (datos → figura); extra `[app]` | — |
| `app/` | Páginas Streamlit: solo entradas, caché y llamadas al núcleo; extra `[app]` | núcleo y `plots` |
| `mcp_server/` | Servidor MCP (stdio), segundo adaptador sobre el núcleo: ocho herramientas `eas_*` con esquemas estrictos, supuestos, validez, procedencia y semilla en cada respuesta, y la trayectoria de la matriz como trabajo (iniciar/consultar); extra `[mcp]`; ver [`mcp/`](mcp/) | núcleo; ABF: `matrix`, `steering`; resultados publicados de ASM y ABF |
| `animacion/campo.py` | Animación 2D de las nueve etapas del diseño (MP4 y `etapas.json`) | ABF: bancos, `baffled_piston`, diseños, oráculo y FIR publicados |
| `animacion/arreglo/` | Animación 3D del diseño con el arreglo lineal de 16 PC68-4 (PyVista/VTK + matplotlib), ver [`animacion_arreglo.md`](animacion_arreglo.md) | `animacion/campo.py`; ASM: ficha del PC68-4 en el catálogo |
| `animacion/matriz/` | Animación 3D (v2) del problema de dirigir el sonido con la matriz 8 × 8, de punta a punta, en español e inglés; ver [`animacion_matriz.md`](animacion_matriz.md) | ABF: `results/matriz_capitulos/`, `results/matriz_8x8/`, sus configuraciones, banco de 64 unidades, `baffled_piston`; `animacion/arreglo/escena.py` (geometría del altavoz) |

## Flujo del arreglo

```
Loudspeaker (TS + bobina) ──ASM generate_source_bank──▶ .npz v1 ──ABF load_source_bank──▶ SourceBank
SourceBank + geometría ──ABF design_array──▶ ArrayDesign (filtros V(f), desempeño, avisos)
ArrayDesign + ganancias de un arreglo ──baffled_piston──▶ mapa de SPL
SourceBank en rejilla de FFT + geometría ──ABF design_fir──▶ FIRDesign (coeficientes, verificación)
```

El banco pasa por el archivo del contrato aunque el simulador tenga ambos paquetes en memoria: así
cualquier cambio de formato que rompa la integración falla aquí también.

## Pruebas (143)

- `tests/test_core.py`: el preset PC68 coincide con los parámetros nominales del banco publicado; el
  ajuste reproduce la impedancia medida (< 5 %); el tubo de 1,03 m reproduce las cifras de
  `validacion_tubo_103.json` de ASM; el banco generado por el contrato es igual al publicado; el
  diseño reproduce los ejemplos publicados de ABF, con y sin Xmax impuesto; el FIR reproduce el ejemplo
  publicado de ABF (con la ecualización desde 200 Hz y su entrada máxima por Xmax) y, evaluado a medio bin
  de su rejilla, queda dentro de la tolerancia; con caja cerrada, el altavoz es `LoudspeakerSystem` con
  `ClosedBox` y reproduce la alineación, el nivel y la excursión de `caja_cerrada.json` de ASM (5, 10 y 20 cm);
  los rótulos de las figuras caen dentro de los ejes logarítmicos (regresión).
- `tests/test_datos_asm.py`: las mediciones de la tesis se leen del clon editable de ASM con los lectores del
  paquete; sin el clon, el error dice cómo instalarlo.
- `tests/test_extras.py`: importar los servicios, y el servidor MCP, no carga Streamlit ni Plotly (se ejecuta
  en un subproceso; en la CI, en el trabajo del extra `[mcp]`, sin esos paquetes instalados).
- `tests/test_mcp.py`: con un cliente MCP en memoria, cada herramienta reproduce los JSON publicados con las
  tolerancias de las pruebas de los servicios (caja de ASM; banco, diseño con y sin Xmax y FIR de ABF; casos de
  `matriz_capitulos` a 250, 1000 y 3150 Hz con su lóbulo de rejilla; resumen de la trayectoria de 1080 instantes
  como trabajo); `tools/list` en orden fijo, esquemas estrictos con descripciones y los valores por defecto de la
  app, `structuredContent` válido frente a `outputSchema`, errores con `isError` y mensaje accionable; la
  generalización de los lóbulos de rejilla en cosenos directores se reduce a las fórmulas de `steering` en cada
  plano; un proceso stdio real escribe en stdout solo JSON-RPC.
- `tests/test_app.py`: cada página se ejecuta sin excepciones (`streamlit.testing.v1.AppTest`); la página
  FIR ecualiza desde 200 Hz por defecto, muestra la tabla de inicios alternativos y la quita al desactivar
  la ecualización; con caja, la página Altavoz dibuja la curva con caja y la de pantalla en las cuatro figuras y
  muestra f_C y Q_TC; sin el módulo de caja en ASM, la opción queda desactivada y la página funciona igual.
- `tests/test_animacion.py`: las cifras de `results/animacion/etapas.json` y las que cita el README
  coinciden con los resultados publicados de ABF; el Xmax y el radio del pistón coinciden con la ficha del
  PC68-4 en el catálogo de ASM; los videos publicados existen.
- `tests/test_animacion_arreglo.py`: cada cifra y texto en pantalla de la animación 3D (`textos.json`) sale de
  los resultados publicados; en los dos idiomas, con cifras idénticas; el campo leído de los píxeles del render coincide con `baffled_piston` en
  puntos de control (requiere el extra `animacion`; sin él, esas pruebas se omiten).
- `tests/test_animacion_matriz.py`: cada cifra de los manifiestos de la animación v2 (`textos{,_en}.json`) sale de
  los resultados publicados de ABF (`matriz_capitulos`, `matriz_8x8`), con las mismas cifras en ambos idiomas;
  planos de presión, cúpula de nivel y conos coinciden con `baffled_piston` en puntos de control y, leídos de los
  píxeles, en el plano y la cúpula; signo de φ coherente en la escena y en los fasores; la dirección pedida cae en
  la mitad visible de la cúpula; todo cabe en la zona segura; formato de los MP4.
- `tests/test_docs.py`: el bloque *Ecosystem* es idéntico en los README de los tres repositorios y toda
  imagen que citan existe en el repositorio (en AcousticSourceModeling y AcousticBeamforming, que se publican
  en PyPI, como ruta relativa o como URL absoluta a master del propio repositorio); `docs/integracion.md` y
  `docs/referencias.md` son idénticos en AcousticSourceModeling y AcousticBeamforming.

La CI instala ASM y ABF desde sus repositorios (`deps/`) y corre las pruebas en Python 3.10, 3.12 y 3.13.
