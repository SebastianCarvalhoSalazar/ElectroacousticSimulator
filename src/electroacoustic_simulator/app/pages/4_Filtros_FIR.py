"""Filtros FIR: diseño del arreglo en la rejilla de una FFT → un filtro en el tiempo por altavoz."""

import tempfile
from pathlib import Path

import numpy as np
import streamlit as st

from acoustic_beamforming.fir import EQ_CANDIDATES_HZ, FIRSpec
from electroacoustic_simulator import array, plots
from electroacoustic_simulator.app.common import show_notes, speaker_picker

st.set_page_config(page_title="Filtros FIR", page_icon="🔊", layout="wide")
st.title("Filtros FIR")
st.caption("Convierte el diseño del arreglo en un filtro en el tiempo por altavoz, listo para un procesador de "
           "audio. Entrada del filtro: la presión deseada en la zona brillante [Pa]; salida: la tensión del "
           "altavoz [V]. Frecuencia de muestreo, banda, longitud, ventana y ecualización son supuestos que usted "
           "elige.")

sp = speaker_picker("fir")
sb = st.sidebar
sb.subheader("Variabilidad entre unidades")
sigma_bl = sb.select_slider("σ de Bl [%]", options=[2, 5, 10, 20, 30.6], value=30.6, key="fir_sbl") / 100
n_arrays = sb.select_slider("Arreglos simulados", options=[60, 120], value=120, key="fir_na")
sb.subheader("Geometría")
n_src = sb.slider("Número de altavoces", 2, 32, 16, key="fir_n")
spacing = sb.number_input("Separación [m]", 0.01, 1.0, 0.089, format="%.3f", key="fir_d")
radius = sb.number_input("Radio de los receptores [m]", 0.5, 20.0, 3.0, key="fir_r")
beam = sb.slider("Dirección de la zona brillante [°]", 10, 170, 115, key="fir_beam")
sb.subheader("Diseño")
method = sb.selectbox("Método", ["robust", "tikhonov"], format_func=plots.METHOD_LABEL.get, key="fir_m")
xmax_default = 1000 * sp.xmax_m if sp.xmax_m else 0.0
xmax = sb.number_input("Xmax [mm] (0 = desconocido)", 0.0, 50.0, xmax_default, key="fir_xmax",
                       help="El del PC68-4 (2,0 mm) es el nominal de la ficha técnica, no medido.")
enforce = sb.checkbox("Imponer Xmax en el diseño", value=xmax > 0, disabled=xmax <= 0, key="fir_enf") and xmax > 0
sb.subheader("Filtro")
fs = sb.selectbox("Frecuencia de muestreo [Hz]", [44100, 48000, 96000], index=1, key="fir_fs")
taps = sb.select_slider("Coeficientes", options=[512, 1024, 2048, 4096], value=2048, key="fir_taps",
                        help="Latencia = coeficientes / (2·fs).")
window = sb.selectbox("Ventana", ["tukey", "rect", "hann"], key="fir_win",
                      format_func={"tukey": "Tukey α = 0,5", "rect": "rectangular", "hann": "Hann"}.get)
lo = sb.select_slider("Banda: tercio de octava inferior [Hz]", options=[80, 100, 125, 160, 200, 250], value=125,
                      key="fir_lo")
hi = sb.select_slider("Banda: tercio de octava superior [Hz]", options=[2000, 2500, 3150, 4000, 5000], value=4000,
                      key="fir_hi")
sb.subheader("Ecualización")
equalize = sb.checkbox("Ecualizar el nivel en la zona brillante", value=True, key="fir_eq",
                       help="Misma ganancia para todos los altavoces: aplana el nivel sin cambiar el contraste. Se "
                            "calcula con los arreglos simulados de diseño, no con mediciones.")
eq_options = [x for x in EQ_CANDIDATES_HZ if lo <= x <= hi]
eq_low = sb.select_slider("Ecualizar desde [Hz]", options=eq_options,
                          value=200.0 if 200.0 in eq_options else eq_options[0], disabled=not equalize,
                          format_func=lambda x: f"{x:g}", key="fir_eq_low",
                          help="Por debajo, la ganancia vuelve a 0 dB en media octava: ahí Xmax limita el nivel. "
                               "Empezar más abajo extiende los graves y reduce la entrada máxima.")
fspec = FIRSpec(fs=float(fs), taps=int(taps), window=window, alpha=0.5, band_hz=(float(lo), float(hi)),
                eq_low_hz=float(eq_low) if equalize else None)
n_fft = array.fir_fft_size(fspec.fs, fspec.taps)
grid = array.fir_grid(fspec, n_fft)
sb.caption(f"Rejilla de diseño: FFT de {n_fft} puntos (Δf = {fspec.fs / n_fft:.2f} Hz), {grid.size} frecuencias.")

key = (sp.key, tuple(np.round([sp.ts.re, sp.ts.bl, sp.ts.mms, sp.ts.cms, sp.ts.rms, sp.ts.sd], 9)))


@st.cache_resource(show_spinner="Generando las unidades simuladas en la rejilla de la FFT…", max_entries=4)
def grid_bank(key, sigma_bl, n_src, n_arrays, f, _sp):
    return array.make_bank(_sp, sigma_bl, n_src, n_arrays=n_arrays, f=np.array(f))


@st.cache_resource(show_spinner="Generando las mismas unidades en tercios de octava…", max_entries=4)
def check_bank(key, sigma_bl, n_src, n_arrays, _sp):
    return array.make_bank(_sp, sigma_bl, n_src, n_arrays=n_arrays)


spec = array.ArraySpec(n_sources=n_src, spacing=spacing, radius=radius, beam_deg=beam)
try:
    bank = grid_bank(key, sigma_bl, n_src, n_arrays, tuple(grid), sp)
    chk = check_bank(key, sigma_bl, n_src, n_arrays, sp)
    with st.spinner("Diseñando los filtros en cada frecuencia…"):
        d = array.fir(bank, spec, fspec, 1.0, method, n_estimation=n_arrays // 3,
                      xmax_m=xmax / 1000 if xmax > 0 else None, enforce_limits=enforce, check_bank=chk)
except ValueError as e:
    st.error(str(e))
    st.stop()

show_notes(d.warnings)
r = d.report
s, o = r["check_summary"], r["out_of_band"]
m = st.columns(5)
m[0].metric("Latencia del filtro", f"{r['fir']['latency_ms']:.1f} ms",
            help=f"Más {r['fir']['acoustic_delay_ms']:.1f} ms de propagación hasta la zona brillante.")
m[1].metric("Apartamiento del ideal", f"{max(s['max_abs_dAC_dB'], s['max_abs_dlevel_dB']):.2f} dB",
            help=f"Mayor diferencia de las medianas frente al diseño ideal por frecuencia, en los tercios de octava "
                 f"y con arreglos no usados en el diseño: contraste {s['max_abs_dAC_dB']:.2f} dB, nivel "
                 f"{s['max_abs_dlevel_dB']:.2f} dB.")
m[2].metric("Ganancia fuera de banda", f"{o['gain_below_dB']:.0f} / {o['gain_above_dB']:.0f} dB",
            help=f"Por debajo de {o['below_Hz']:.0f} Hz / por encima de {o['above_Hz']:.0f} Hz, respecto al máximo "
                 "en banda.")
m[3].metric("Excursión máxima (p95)", f"{1000 * r['max_excursion_p95_m']:.2f} mm",
            help="Por cada Pa de entrada, en la frecuencia más exigente.")
mi = r.get("max_input")
m[4].metric("Entrada máxima (Xmax)", f"{mi['pa']:.2f} Pa" if mi else "sin Xmax",
            help=(f"{mi['dB_SPL']:.1f} dB SPL en la zona brillante. Presión de entrada con la que la excursión "
                  f"(p95 del peor altavoz) llega a Xmax, a {mi['limiting_f_Hz']:.0f} Hz." if mi else
                  "Indique Xmax para calcularla."))

c1, c2 = st.columns(2)
c1.plotly_chart(plots.fir_vs_ideal(d, "AC_dB"), use_container_width=True)
c2.plotly_chart(plots.fir_vs_ideal(d, "bright_rms_pa"), use_container_width=True)
c3, c4 = st.columns(2)
c3.plotly_chart(plots.fir_coefficients(d), use_container_width=True)
c4.plotly_chart(plots.fir_magnitude(d), use_container_width=True)
st.caption("Cuadrados y círculos se comparan en la misma frecuencia (centro de cada tercio de octava); el diseño "
           "ideal lleva la misma ecualización que el FIR. Supuestos: " + "; ".join(r["assumptions"]) + ".")

eq = r.get("eq")
if eq and eq.get("tradeoff"):
    st.subheader("Ecualización: extensión de graves frente a nivel máximo")
    st.dataframe(
        [{"Inicio [Hz]": f"{t['eq_low_hz']:g}" + (" (elegido)" if t["eq_low_hz"] == eq["low_hz"] else ""),
          "Refuerzo máximo [dB]": round(t["max_boost_dB"], 1),
          "Nivel plano máximo [Pa]": round(t["max_flat_level_pa"], 2),
          "Nivel plano máximo [dB SPL]": round(t["max_flat_level_dB_SPL"], 1),
          "Frecuencia que limita [Hz]": round(t["limiting_f_Hz"])} for t in eq["tradeoff"]],
        hide_index=True, use_container_width=True)
    st.caption("Nivel plano máximo: la presión de entrada con la que la excursión (p95 del peor altavoz) llega a "
               "Xmax. El inicio elegido es exacto; los demás se estiman con la excursión de este FIR, dividida por "
               "su ecualización y multiplicada por la de cada alternativa. La ecualización corrige la mediana, no "
               "la variación entre unidades, y no sigue la caída de nivel por aliasing espacial.")
elif eq:
    st.caption("Indique Xmax para comparar el nivel máximo según la frecuencia de inicio de la ecualización.")

st.subheader("Descargas")
with tempfile.TemporaryDirectory() as tmp:
    d.save(tmp)
    csv_text = (Path(tmp) / "fir.csv").read_text(encoding="utf-8")
    json_text = (Path(tmp) / "fir.json").read_text(encoding="utf-8")
dl1, dl2 = st.columns(2)
dl1.download_button("Coeficientes (CSV, V/Pa)", csv_text, "fir.csv", "text/csv")
dl2.download_button("Reporte del FIR (JSON)", json_text, "fir.json", "application/json")
