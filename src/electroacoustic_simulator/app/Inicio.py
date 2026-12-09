"""Simulador electroacústico: página de inicio."""

import streamlit as st

st.set_page_config(page_title="Simulador electroacústico", page_icon="🔊", layout="wide")

st.title("Simulador electroacústico")
st.markdown(
    """
Herramienta de simulación de **altavoces, tubos y arreglos de altavoces**, construida sobre dos
paquetes validados contra mediciones:

- **AcousticSourceModeling**: modelo electroacústico del altavoz (Thiele–Small, bobina LR2,
  radiación de pistón), tubos con pérdidas termoviscosas (Zwikker–Kosten) y fuentes de Thévenin.
- **AcousticBeamforming**: diseño de filtros para zonas sonoras (pressure matching robusto,
  Tikhonov, `pinv`, control de contraste) con fuentes reales que varían entre unidades.

| Página | Qué simula | Contra qué se valida |
|---|---|---|
| **Altavoz** | Impedancia, presión en el eje, excursión; tubo opcional en la cara delantera | Impedancia medida del PC68-4 (REW) y medición con tubo de 20,6 cm |
| **Tubo 1,03 m** | Tubo excitado por una fuente de Thévenin medida | Presión medida dentro del tubo y a 0,5 m |
| **Arreglo** | Banco de unidades simuladas → filtros por altavoz → contraste, nivel, tensión, excursión y mapa de campo | Reproduce los resultados publicados de AcousticBeamforming |
| **Filtros FIR** | Un filtro en el tiempo por altavoz (coeficientes descargables), con su latencia, su apartamiento del diseño ideal y su ganancia fuera de banda | Reproduce el ejemplo publicado de AcousticBeamforming; el apartamiento se mide con arreglos no usados en el diseño |
| **Supuestos** | Validez de cada modelo y bloqueos abiertos | — |

**Lo que no es esta herramienta.** Todo lo que muestra son simulaciones. Los resultados del arreglo
dependen de dispersiones entre unidades sin verificar (bloqueo B2) y no incluyen acoplamiento mutuo
entre altavoces. Ninguna cifra sustituye una medición.
"""
)
st.caption("Elige una página en la barra lateral.")
