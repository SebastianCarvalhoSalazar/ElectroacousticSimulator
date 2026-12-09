# Arquitectura

El simulador no implementa física propia: orquesta AcousticSourceModeling (ASM) y
AcousticBeamforming (ABF) y presenta sus resultados. Cada módulo del núcleo es una función pura
(datos → resultado), sin Streamlit, para poder probarla y reutilizarla fuera de la app.

| Módulo | Responsabilidad | Usa |
|---|---|---|
| `presets.py` | Altavoces predefinidos con la procedencia de cada parámetro | ASM: `fit_free_air`, `pc68_free_air` |
| `loudspeaker.py` | Impedancia, presión en el eje, excursión y potencia; tubo opcional | ASM: `LoudspeakerSystem`, tubos, radiación |
| `tube103.py` | Tubo de 1,03 m con fuente de Thévenin medida, frente a la medición | ASM: validación del tubo de 1,03 m |
| `array.py` | Banco de fuentes → diseño de filtros → mapa de campo | ASM: `generate_source_bank`; ABF: `load_source_bank`, `design_array`, `baffled_piston` |
| `plots.py` | Figuras Plotly (datos → figura) | — |
| `app/` | Páginas Streamlit: solo entradas, caché y llamadas al núcleo | núcleo y `plots` |

## Flujo del arreglo

```
Loudspeaker (TS + bobina) ──ASM generate_source_bank──▶ .npz v1 ──ABF load_source_bank──▶ SourceBank
SourceBank + geometría ──ABF design_array──▶ ArrayDesign (filtros V(f), desempeño, avisos)
ArrayDesign + ganancias de un arreglo ──baffled_piston──▶ mapa de SPL
SourceBank en rejilla de FFT + geometría ──ABF design_fir──▶ FIRDesign (coeficientes, verificación)
```

El banco pasa por el archivo del contrato aunque el simulador tenga ambos paquetes en memoria: así
cualquier cambio de formato que rompa la integración falla aquí también.

## Pruebas (27)

- `tests/test_core.py`: el preset PC68 coincide con los parámetros nominales del banco publicado; el
  ajuste reproduce la impedancia medida (< 5 %); el tubo de 1,03 m reproduce las cifras de
  `validacion_tubo_103.json` de ASM; el banco generado por el contrato es igual al publicado; el
  diseño reproduce los ejemplos publicados de ABF, con y sin Xmax impuesto; el FIR reproduce el ejemplo
  publicado de ABF (con la ecualización desde 200 Hz y su entrada máxima por Xmax) y, evaluado a medio bin
  de su rejilla, queda dentro de la tolerancia; los rótulos de las figuras caen dentro de los ejes
  logarítmicos (regresión).
- `tests/test_app.py`: cada página se ejecuta sin excepciones (`streamlit.testing.v1.AppTest`); la página
  FIR ecualiza desde 200 Hz por defecto, muestra la tabla de inicios alternativos y la quita al desactivar
  la ecualización.
- `tests/test_docs.py`: el bloque *Ecosystem* es idéntico en los README de los tres repositorios y toda
  imagen que citan existe en el repositorio.

La CI instala ASM y ABF desde sus repositorios (`deps/`) y corre las pruebas en Python 3.10, 3.12 y 3.13.
