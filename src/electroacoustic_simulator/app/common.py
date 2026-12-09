"""Utilidades compartidas por las páginas (caché y selección de altavoz)."""

from __future__ import annotations

import streamlit as st

from acoustic_source_modeling.models.transducer import IdealInductor, TSParameters
from electroacoustic_simulator import presets


@st.cache_resource(show_spinner="Ajustando el PC68-4 a su medición…")
def catalog():
    return presets.catalog()


def speaker_picker(key: str = "spk") -> presets.Loudspeaker:
    cat = catalog()
    labels = {v.label: k for k, v in cat.items()}
    labels["Personalizado (parámetros TS)"] = "custom"
    choice = st.sidebar.selectbox("Altavoz", list(labels), key=f"{key}_sel")
    if labels[choice] != "custom":
        sp = cat[labels[choice]]
        st.sidebar.caption(sp.provenance)
        return sp
    base = cat["pc68"].ts
    with st.sidebar.expander("Parámetros Thiele–Small", expanded=True):
        re = st.number_input("Re [Ω]", 0.1, 100.0, float(round(base.re, 3)), key=f"{key}_re")
        bl = st.number_input("Bl [T·m]", 0.1, 50.0, float(base.bl), key=f"{key}_bl")
        mms = st.number_input("Mms [g]", 0.01, 500.0, float(round(base.mms * 1e3, 3)), key=f"{key}_mms") / 1e3
        cms = st.number_input("Cms [mm/N]", 0.001, 50.0, float(round(base.cms * 1e3, 4)), key=f"{key}_cms") / 1e3
        rms = st.number_input("Rms [N·s/m]", 0.01, 50.0, float(round(base.rms, 4)), key=f"{key}_rms")
        sd = st.number_input("Sd [cm²]", 1.0, 2000.0, float(round(base.sd * 1e4, 2)), key=f"{key}_sd") / 1e4
        le = st.number_input("Le [mH]", 0.0, 10.0, 0.30, key=f"{key}_le") / 1e3
        xmax = st.number_input("Xmax [mm] (0 = desconocido)", 0.0, 50.0, 0.0, key=f"{key}_xmax")
    ts = TSParameters(re=re, bl=bl, mms=mms, cms=cms, rms=rms, sd=sd, le=le, name="Personalizado")
    st.sidebar.caption("Bobina: inductor ideal (Re + jωLe). Parámetros definidos por el usuario.")
    return presets.Loudspeaker("custom", "Personalizado", ts, IdealInductor(le), "Definido por el usuario",
                               xmax_m=xmax / 1e3 if xmax > 0 else None)


def show_notes(notes) -> None:
    for n in notes:
        st.warning(n, icon="⚠️")
