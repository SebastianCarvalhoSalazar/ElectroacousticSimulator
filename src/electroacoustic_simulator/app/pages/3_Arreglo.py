"""Arreglo: banco de unidades simuladas → filtros por altavoz → desempeño esperado y campo sonoro."""

import tempfile
from pathlib import Path

import numpy as np
import streamlit as st

from electroacoustic_simulator import array, plots
from electroacoustic_simulator.app.common import show_notes, speaker_picker

st.set_page_config(page_title="Arreglo", page_icon="🔊", layout="wide")
st.title("Arreglo de altavoces")

sp = speaker_picker("arr")
sb = st.sidebar
sb.subheader("Variabilidad entre unidades")
sigma_bl = sb.select_slider("σ de Bl [%]", options=[2, 5, 10, 20, 30.6], value=30.6) / 100
sb.caption("σ de Re, Mms, Cms y Rms: valores de la tesis, sin verificar (B2).")
n_arrays = sb.select_slider("Arreglos simulados", options=[60, 120, 240], value=120)
sb.subheader("Geometría")
n_src = sb.slider("Número de altavoces", 2, 32, 16)
spacing = sb.number_input("Separación [m]", 0.01, 1.0, 0.089, format="%.3f")
radius = sb.number_input("Radio de los receptores [m]", 0.5, 20.0, 3.0)
beam = sb.slider("Dirección de la zona brillante [°]", 10, 170, 115)
sb.subheader("Diseño")
method = sb.selectbox("Método", ["robust", "tikhonov", "pinv", "acc"], format_func=plots.METHOD_LABEL.get)
target = sb.number_input("Presión objetivo en la zona brillante [Pa RMS]", 0.01, 20.0, 1.0)
xmax_default = 1000 * sp.xmax_m if sp.xmax_m else 0.0
xmax = sb.number_input("Xmax [mm] (0 = desconocido)", 0.0, 50.0, xmax_default,
                       help="Xmax del altavoz elegido. El del PC68-4 (2,0 mm) es el nominal de la ficha técnica "
                            "del fabricante, no medido en las unidades del proyecto.")
vlim = sb.number_input("Tensión máxima [V RMS] (0 = sin límite)", 0.0, 200.0, 0.0)
can_enforce = (xmax > 0 or vlim > 0) and method in ("robust", "tikhonov")
enforce = sb.checkbox("Imponer los límites en el diseño", value=False, disabled=not can_enforce,
                      help="En vez de solo advertir, cada filtro minimiza el mismo error con la excursión y la "
                           "tensión acotadas por altavoz. Requiere Xmax o tensión máxima y el método robusto o "
                           "Tikhonov.") and can_enforce


@st.cache_resource(show_spinner="Generando el banco de unidades simuladas…", max_entries=8)
def bank_for(key, sigma_bl, n_src, n_arrays, _sp):
    return array.make_bank(_sp, sigma_bl, n_src, n_arrays=n_arrays)


spec = array.ArraySpec(n_sources=n_src, spacing=spacing, radius=radius, beam_deg=beam)
try:
    bank = bank_for((sp.key, tuple(np.round([sp.ts.re, sp.ts.bl, sp.ts.mms, sp.ts.cms, sp.ts.rms, sp.ts.sd], 9))),
                    sigma_bl, n_src, n_arrays, sp)
    # con límites impuestos se compara con el mismo filtro escalado, no con otros métodos sin límites
    compare = () if enforce else tuple(m for m in ("tikhonov", "pinv") if m != method)
    d = array.design(bank, spec, target, method, n_estimation=n_arrays // 3, compare=compare,
                     xmax_m=xmax / 1000 if xmax > 0 else None, voltage_rms=vlim if vlim > 0 else None,
                     enforce_limits=enforce)
except ValueError as e:
    st.error(str(e))
    st.stop()

show_notes(d.warnings)
st.caption(f"Diseño con la estadística de {n_arrays // 3} arreglos simulados; desempeño evaluado en otros "
           f"{n_arrays - n_arrays // 3} que no se usaron para diseñar. Supuestos: " + "; ".join(d.report["assumptions"]) + ".")

c1, c2 = st.columns(2)
c1.plotly_chart(plots.contrast(d), use_container_width=True)
c2.plotly_chart(plots.level(d), use_container_width=True)
c3, c4 = st.columns(2)
c3.plotly_chart(plots.drive_at_target(d, "voltage"), use_container_width=True)
c4.plotly_chart(plots.drive_at_target(d, "excursion"), use_container_width=True)

st.subheader("Campo sonoro")
fsel = st.select_slider("Frecuencia [Hz]", options=[float(x) for x in bank.f], value=1000.0,
                        format_func=lambda v: f"{v:g}")
which = st.radio("Fuentes", ["Nominales", "Un arreglo real simulado (no usado en el diseño)"], horizontal=True)
i = int(np.argmin(np.abs(bank.f - fsel)))
gains = None if which == "Nominales" else bank.gains[n_arrays // 3, :, i]
fm = array.field_map(bank, spec, d, fsel, gains=gains)
geo = spec.geometry()
st.plotly_chart(plots.field(fm, geo.sources, geo.receivers, geo.bright,
                            f"SPL a {fsel:g} Hz, filtros a escala de diseño (sin la ganancia al objetivo)"),
                use_container_width=True)
st.caption("Modelo de campo lejano de cada pistón: no vale cerca del arreglo (zona recortada en blanco). "
           "Escala de color jet (la de las figuras de la tesis), de 40 dB por debajo del máximo al máximo; "
           "malla de al menos 6 puntos por longitud de onda.")

e = d.performance[i]
cols = st.columns(4)
cols[0].metric("Contraste (mediana)", f"{e['actual']['AC_dB']['p50']:.1f} dB",
               help=f"p5–p95: {e['actual']['AC_dB']['p5']:.1f} a {e['actual']['AC_dB']['p95']:.1f} dB")
cols[1].metric("Nivel logrado", f"{e['actual']['bright_rms_pa']['p50']:.2f} Pa")
if enforce:
    cols[2].metric("Tensión del filtro", f"{e['voltage_max_rms']:.3g} V")
    cols[3].metric("Excursión del filtro (p95)", f"{1000 * e['excursion_peak_m']['p95_max_unit']:.3g} mm")
else:
    cols[2].metric("Tensión para el objetivo", f"{e['at_target']['voltage_max_rms']:.3g} V")
    cols[3].metric("Excursión para el objetivo (p95)", f"{1000 * e['at_target']['excursion_p95_max_unit_m']:.3g} mm")

st.subheader("Descargas")
with tempfile.TemporaryDirectory() as tmp:
    d.save(tmp)
    csv_text = (Path(tmp) / "filtros.csv").read_text(encoding="utf-8")
    json_text = (Path(tmp) / "diseno.json").read_text(encoding="utf-8")
dl1, dl2 = st.columns(2)
dl1.download_button("Filtros (CSV)", csv_text, "filtros.csv", "text/csv")
dl2.download_button("Reporte del diseño (JSON)", json_text,
                    "diseno.json", "application/json")
