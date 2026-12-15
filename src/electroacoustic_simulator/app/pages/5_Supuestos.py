"""Supuestos, validez y bloqueos abiertos."""

import streamlit as st

st.set_page_config(page_title="Supuestos", page_icon="🔊", layout="wide")
st.title("Supuestos y validez")
st.markdown(
    """
### Modelos

| Modelo | Vale cuando | Referencia |
|---|---|---|
| Altavoz de parámetros concentrados (Thiele–Small) | excursión pequeña frente a Xmax; por debajo de la ruptura modal del diafragma | Beranek & Mellow (2012), cap. 6 |
| Bobina LR2 | modelo empírico ajustado a una medición | Beranek & Mellow (2012), cap. 6 |
| Radiación de pistón en pantalla infinita | pantalla infinita; campo lejano para la presión en el eje (r ≫ a y r ≫ k·a²/2) | Beranek & Mellow (2012), ec. 13.101 |
| Caja cerrada en la cara trasera (opcional, página Altavoz) | caja rectangular rígida, una por altavoz, sin fugas; pistón rígido cuadrado equivalente; forro de 12,5 mm con Rf·d = 3ρ0c tomado del libro, no medido; la cara delantera sigue en pantalla infinita; no hay medición del altavoz en caja | Beranek & Mellow (2012), cap. 7, ec. 7.12–7.15; AcousticSourceModeling `docs/caja_cerrada.md` |
| Tubo Zwikker–Kosten | onda plana (f bajo el corte del primer modo) | Beranek & Mellow (2012), §4.22–4.23 |
| Terminación sin pestaña de baja ka | ka < 0,5 | aproximación de baja frecuencia (la impedancia exacta de Levine–Schwinger no está implementada) |
| Arreglo: pistones en pantalla, campo lejano de cada pistón | receptores lejos de cada altavoz; sin acoplamiento mutuo | Beranek & Mellow (2012), ec. 13.101–13.102 |
| Filtros FIR: muestreo en frecuencia | frecuencia de muestreo, banda, coeficientes y ventana elegidos por el usuario (no medidos); ecualización común desde 200 Hz por defecto (objetivo plano, curva calculada con arreglos simulados, no medidos; desactivable); métricas por tercio de octava con espectro plano | AcousticBeamforming, `docs/fisica.md` §5 y auditoría §2d–2e |

### Bloqueos abiertos (detalle en AcousticSourceModeling, `docs/auditoria.md` §5)

- **B1.** La medición con tubo de 20,6 cm valida la resonancia del tubo (+0,3 a +0,7 %), pero no la amplitud ni la
  carga en fs. La elasticidad de la pared (PVC, 3–4 mm) está descartada; quedan la transición de área y la
  vibración del montaje.
- **B2.** Las dispersiones entre unidades (σ) de la tesis no están verificadas. Los resultados del arreglo
  dependen de ellas.
- **B8.** El nivel absoluto del tubo de 1,03 m no se valida: no hay calibración de los micrófonos.

### Datos del fabricante

- **Xmax del PC68-4 = 2,0 mm**, de la [ficha técnica](https://www.parts-express.com/pedocs/specs/295-150--dayton-audio-pc68-4-specifications.pdf). Es el valor nominal, no medido en las unidades
  del proyecto, y la ficha no dice con qué criterio de distorsión se define.

### Lo que todavía no incluye

- Acoplamiento mutuo de radiación entre altavoces del arreglo.
- Ecualización con la respuesta medida en sitio: la de los filtros FIR se calcula con arreglos simulados
  en campo libre, corrige la mediana y no la variación entre unidades.
- Mediciones de un arreglo real: todo resultado de arreglo es simulado.
"""
)
