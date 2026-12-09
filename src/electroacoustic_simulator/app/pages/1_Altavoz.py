"""Altavoz: impedancia, presión en el eje y excursión; tubo opcional."""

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

if fmin >= fmax:
    st.error("La banda debe tener fmin < fmax.")
    st.stop()
f = loudspeaker.log_frequencies(fmin, fmax, 400)
res = loudspeaker.simulate(sp, f, vg=vg, r=r, t_celsius=t, tube=tube)
show_notes(res.notes)

meas = None
if sp.key == "pc68":
    if tube is None:
        meas = sp.measurement.band(fmin, fmax).decimate_log(600)
        st.caption("Medición superpuesta: impedancia al aire libre del PC68-4 (REW, 2020), la misma usada en el ajuste.")
    else:
        meas = pc68_tube_206().band(fmin, fmax).decimate_log(600)
        st.caption("Medición superpuesta: PC68-4 con tubo de 20,6–20,7 cm (REW, 2020). La resonancia del tubo concuerda "
                   "(+0,3 a +0,7 %), pero la amplitud y la carga en fs no (bloqueo B1).")

c1, c2 = st.columns(2)
c1.plotly_chart(plots.impedance(f, res.ze, *(meas.f, meas.z) if meas else (None, None)), use_container_width=True)
c2.plotly_chart(plots.phase(f, res.ze, *(meas.f, meas.z) if meas else (None, None)), use_container_width=True)
c3, c4 = st.columns(2)
c3.plotly_chart(plots.spl(f, res.spl_axis, r, vg), use_container_width=True)
c4.plotly_chart(plots.excursion(f, res.excursion_peak, sp.xmax_m), use_container_width=True)

ts = sp.ts
air = AirProperties.from_temperature(t)
st.subheader("Parámetros")
cols = st.columns(6)
for col, (name, val) in zip(cols, [("fs", f"{ts.fs:.1f} Hz"), ("Qts", f"{ts.qts:.3f}"), ("Qes", f"{ts.qes:.3f}"),
                                   ("Qms", f"{ts.qms:.3f}"), ("Vas", f"{1000 * ts.vas(air.rho, air.c):.3f} L"),
                                   ("Sd", f"{1e4 * ts.sd:.1f} cm²")]):
    col.metric(name, val)
with st.expander("Datos de las curvas"):
    st.dataframe({"f [Hz]": np.round(f, 2), "|Ze| [Ω]": np.round(np.abs(res.ze), 4),
                  "fase [°]": np.round(np.degrees(np.angle(res.ze)), 2), "SPL [dB]": np.round(res.spl_axis, 2),
                  "excursión [mm]": np.round(1000 * res.excursion_peak, 5)}, use_container_width=True)
