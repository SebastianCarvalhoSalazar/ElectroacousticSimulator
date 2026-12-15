"""Altavoz: impedancia, presión en el eje y excursión; tubo y caja cerrada opcionales."""

import numpy as np
import streamlit as st

from acoustic_source_modeling.data.loaders import pc68_tube_206
from acoustic_source_modeling.physics.air import AirProperties
from electroacoustic_simulator import loudspeaker, plots
from electroacoustic_simulator.app.common import show_notes, speaker_picker

st.set_page_config(page_title="Altavoz", page_icon="🔊", layout="wide")
st.title("Altavoz")

sp = speaker_picker("ls")
sb = st.sidebar
vg = sb.number_input("Tensión [V RMS]", 0.01, 100.0, 2.83)
r = sb.number_input("Distancia en el eje [m]", 0.05, 50.0, 1.0)
t = sb.number_input("Temperatura [°C]", -10.0, 45.0, 20.0)
fmin, fmax = sb.select_slider("Banda [Hz]", options=[10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000],
                              value=(10, 20000))
use_tube = sb.checkbox("Tubo en la cara delantera")
tube = None
if use_tube:
    length = sb.number_input("Longitud del tubo [m]", 0.01, 5.0, 0.2065, format="%.4f")
    radius = sb.number_input("Radio interior [m]", 0.002, 0.5, 0.0325, format="%.4f")
    model = sb.radio("Modelo del tubo", ["zwikker_kosten", "sin_perdidas"],
                     format_func={"zwikker_kosten": "Zwikker–Kosten (con pérdidas)", "sin_perdidas": "Sin pérdidas"}.get)
    tube = loudspeaker.TubeSpec(length, radius, model)
use_box = sb.checkbox("Caja cerrada en la cara trasera", key="ls_box", disabled=not loudspeaker.HAS_ENCLOSURE,
                      help=None if loudspeaker.HAS_ENCLOSURE else
                      "La versión instalada de AcousticSourceModeling no trae la caja cerrada (physics/enclosure.py).")
box = None
compare = False
if use_box:
    width = sb.number_input("Ancho interior [mm]", 20.0, 1000.0, 89.0, key="ls_box_w",
                            help="89 mm: la separación de la matriz 8 × 8 (paredes de espesor nulo).")
    height = sb.number_input("Alto interior [mm]", 20.0, 1000.0, 89.0, key="ls_box_h")
    depth = sb.number_input("Profundidad interior [mm]", 15.0, 2000.0, 100.0, key="ls_box_d",
                            help="Con forro, el aire ocupa la profundidad menos 12,5 mm.")
    lining = sb.checkbox("Forro en la pared trasera (12,5 mm, Rf·d = 3ρ0c)", value=True, key="ls_box_lining",
                         help="Valores de Beranek y Mellow (2012), §7.6 y Fig. 7.12; no es un material medido.")
    compare = sb.checkbox("Comparar con pantalla infinita (sin caja)", value=True, key="ls_box_cmp")
    box = loudspeaker.BoxSpec(width / 1000, height / 1000, depth / 1000, lining)

if fmin >= fmax:
    st.error("La banda debe tener fmin < fmax.")
    st.stop()
f = loudspeaker.log_frequencies(fmin, fmax, 400)
try:
    res = loudspeaker.simulate(sp, f, vg=vg, r=r, t_celsius=t, tube=tube, box=box)
except ValueError as e:
    st.error(str(e))
    st.stop()
show_notes(res.notes)
ref = loudspeaker.simulate(sp, f, vg=vg, r=r, t_celsius=t, tube=tube) if compare else None
label = "Con caja" if box is not None else "Modelo"
ref_label = "Sin caja (pantalla infinita, 2 caras)"

meas = None
if box is not None:
    st.caption("Caja cerrada: simulación con Beranek y Mellow (2012), cap. 7 (ec. 7.12–7.15), no medición. La cara "
               "delantera sigue en pantalla infinita. No hay medición del altavoz en caja, así que no se superpone "
               "ninguna.")
elif sp.key == "pc68":
    if tube is None:
        meas = sp.measurement.band(fmin, fmax).decimate_log(600)
        st.caption("Medición superpuesta: impedancia al aire libre del PC68-4 (REW, 2020), la misma usada en el ajuste.")
    else:
        meas = pc68_tube_206().band(fmin, fmax).decimate_log(600)
        st.caption("Medición superpuesta: PC68-4 con tubo de 20,6–20,7 cm (REW, 2020). La resonancia del tubo concuerda "
                   "(+0,3 a +0,7 %), pero la amplitud y la carga en fs no (bloqueo B1).")

c1, c2 = st.columns(2)
m_f, m_z = (meas.f, meas.z) if meas else (None, None)
c1.plotly_chart(plots.impedance(f, res.ze, m_f, m_z, label=label, ref=ref and (f, ref.ze, ref_label)),
                use_container_width=True)
c2.plotly_chart(plots.phase(f, res.ze, m_f, m_z, label=label, ref=ref and (f, ref.ze, ref_label)),
                use_container_width=True)
c3, c4 = st.columns(2)
c3.plotly_chart(plots.spl(f, res.spl_axis, r, vg, label=label, ref=ref and (f, ref.spl_axis, ref_label),
                          baffle="cara delantera en pantalla infinita" if box is not None else "pantalla infinita"),
                use_container_width=True)
c4.plotly_chart(plots.excursion(f, res.excursion_peak, sp.xmax_m, label=label,
                                ref=ref and (f, ref.excursion_peak, ref_label)), use_container_width=True)

ts = sp.ts
air = AirProperties.from_temperature(t)
st.subheader("Parámetros")
cols = st.columns(6)
for col, (name, val) in zip(cols, [("fs", f"{ts.fs:.1f} Hz"), ("Qts", f"{ts.qts:.3f}"), ("Qes", f"{ts.qes:.3f}"),
                                   ("Qms", f"{ts.qms:.3f}"), ("Vas", f"{1000 * ts.vas(air.rho, air.c):.3f} L"),
                                   ("Sd", f"{1e4 * ts.sd:.1f} cm²")]):
    col.metric(name, val)
if res.box is not None:
    b = res.box
    st.subheader("Caja cerrada")
    vals = [("Volumen de aire", f"{b.air_volume_l:.3f} L"),
            ("f_C", "—" if b.fc is None else f"{b.fc:.1f} Hz"),
            ("Q_TC", "—" if b.qtc is None else f"{b.qtc:.3f}"),
            ("Rizado", "—" if b.ripple_db is None else f"{b.ripple_db:.2f} dB"),
            ("1.er modo axial", f"{b.first_axial_mode_hz:.0f} Hz")]
    for col, (name, val) in zip(st.columns(5), vals):
        col.metric(name, val)
    if b.fc is None:
        st.caption("Con tubo no se calcula la alineación (f_C, Q_TC): la carga delantera ya no es un pistón en pantalla.")
    else:
        st.caption("f_C y Q_TC con las impedancias completas de las dos caras (`equivalent_alignment`). En caja "
                   "cerrada Q_TC > Q_TS (Beranek y Mellow, ec. 7.59). Rizado: pico de la respuesta sobre la banda "
                   "de paso (Tabla 7.2).")
with st.expander("Datos de las curvas"):
    data = {"f [Hz]": np.round(f, 2), "|Ze| [Ω]": np.round(np.abs(res.ze), 4),
            "fase [°]": np.round(np.degrees(np.angle(res.ze)), 2), "SPL [dB]": np.round(res.spl_axis, 2),
            "excursión [mm]": np.round(1000 * res.excursion_peak, 5)}
    if ref is not None:
        data |= {"SPL sin caja [dB]": np.round(ref.spl_axis, 2),
                 "excursión sin caja [mm]": np.round(1000 * ref.excursion_peak, 5)}
    st.dataframe(data, use_container_width=True)
