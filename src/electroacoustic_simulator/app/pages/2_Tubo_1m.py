"""Tubo de 1,03 m con la fuente de Thévenin medida, contra la medición."""

import streamlit as st

from electroacoustic_simulator import plots, tube103

st.set_page_config(page_title="Tubo de 1,03 m", page_icon="🔊", layout="wide")
st.title("Tubo de 1,03 m")
st.markdown(
    "Driver de compresión SAMMI NSU-50N caracterizado como fuente de Thévenin (Ps, Zs) y acoplado a un tubo de "
    "acrílico de 1,03 m y 25 mm de diámetro, sin pestaña, a 21 °C. Micrófono de 1/4\" dentro del tubo y de 1/2\" a "
    "0,5 m en el eje, en cámara anecoica (enunciado del curso)."
)
sb = st.sidebar
model = sb.radio("Modelo del tubo", ["zwikker_kosten", "sin_perdidas"],
                 format_func={"zwikker_kosten": "Zwikker–Kosten (con pérdidas)", "sin_perdidas": "Sin pérdidas"}.get)
x = sb.slider("Posición del micrófono dentro del tubo [mm]", 0, 80, 30, step=5,
              help="Documentada: 30 mm. 0 mm = plano de la boca (lo que evaluaba el script de 2020).") / 1000
remove = sb.checkbox("Quitar el desfase medio (comparar solo la forma)", value=True,
                     help="El nivel absoluto no se puede validar: no hay calibración de los micrófonos (bloqueo B8).")

r = tube103.simulate(model, x)
st.warning("Nivel absoluto no validado: los autoespectros medidos no tienen calibración documentada (bloqueo B8). "
           "La comparación válida es la forma del espectro en la banda confiable (550–2880 Hz).", icon="⚠️")
c = st.columns(4)
c[0].metric("Forma, micrófono interior", f"{r.stats_mic['std']:.2f} dB", help="Desviación estándar del error en 550–2880 Hz")
c[1].metric("Desfase medio, interior", f"{r.stats_mic['bias']:+.2f} dB")
c[2].metric("Forma, campo lejano", f"{r.stats_far['std']:.2f} dB")
c[3].metric("Desfase medio, lejano", f"{r.stats_far['bias']:+.2f} dB")
st.plotly_chart(plots.tube_comparison(r.f, r.model_mic_db, r.meas_mic_db,
                                      f"Micrófono interior, {1000 * x:.0f} mm antes de la boca", tube103.TRUSTED,
                                      r.stats_mic["bias"] if remove else 0.0), use_container_width=True)
st.plotly_chart(plots.tube_comparison(r.f, r.model_far_db, r.meas_far_db, "Campo lejano, 0,5 m en el eje (Ω = 4π)",
                                      tube103.TRUSTED, r.stats_far["bias"] if remove else 0.0), use_container_width=True)
st.caption("La terminación sin pestaña de baja ka solo vale hasta ka = 0,5 (2,19 kHz en este tubo). Sobre esa "
           "frecuencia el modelo se muestra, pero fuera de su rango de validez.")
