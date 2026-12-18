"""Texto y cifras de cada etapa, armados desde los resultados (nada se escribe a mano).

Regla editorial: una idea por frase, como máximo 15 palabras y dos frases por etapa; las ecuaciones y los
parámetros van en un rótulo secundario (mathtext). Las cifras salen de ``datos.cargar()`` y, por debajo, de los
JSON publicados en results/ (el test tests/test_animacion_arreglo.py lo comprueba).
"""

from __future__ import annotations

import numpy as np

from . import datos

from .idioma import num as es
from .idioma import tr


def _db(x, nd=1):
    return f"{es(x, nd)} dB"


def _sci_tex(x):
    m, e = f"{x:.2e}".split("e")
    return rf"{m.replace('.', tr('{,}', '.'))}\cdot 10^{{{int(e)}}}"


def etapas(r: dict) -> dict:
    """Diccionario clave → contenido en pantalla de cada etapa, más 'portada' y 'resumen' (idioma actual)."""
    st = {s["key"]: s for s in r["stages"]}
    rob, pin, pnom, tik, x125 = (st[k] for k in ("robust_real", "pinv_real", "pinv_nominal", "tikhonov_real",
                                                  "xmax_125"))
    fir, feq = st["fir"], st["fir_eq"]
    sig = [st[f"sigma_{s}"] for s in ("306", "100", "050", "020")]
    g = np.abs(pin["g"])
    H1 = datos.baffled_piston(r["geo"].sources, r["geo"].receivers, 1000.0, r["a"], c=r["c"], rho=r["rho"])
    kappa = float(np.linalg.cond(H1))
    lam125 = r["c"] / 125.0
    L = float(np.ptp(r["geo"].sources[:, 0]))
    ex_pin = datos.excursion(r, pnom)["peak_max_m"]
    ex125 = datos.excursion(r, x125)
    frx = r["fir"]
    lv_eq = [v for f_, v in feq["level_third_eq"] if 200 <= f_ <= 4000]
    bank = datos.ac.load_source_bank(datos.ac.BANKS / "pc68_sigma_bl_306.npz")
    _, var = bank.gain_statistics(datos.ac.EST)
    s1k = float(np.sqrt(var[bank.freq_index(1000.0)]))
    sep, rec = es(100 * datos.ac.SPACING), es(float(np.linalg.norm(r["geo"].receivers[0])), 0)
    sbl = es(30.6)
    reales = tr("altavoces reales", "real drivers")
    med80 = tr("contraste mediano, 80 arreglos simulados", "median contrast, 80 simulated arrays")
    c = {}
    c["portada"] = {
        "titulo": tr("Control de zonas sonoras", "Sound zone control"),
        "subtitulo": tr("Un arreglo de 16 altavoces que dirige el sonido hacia 115°",
                        "A 16-loudspeaker array that steers sound towards 115°"),
        "datos": tr(f"16 × Dayton PC68-4  ·  separación {sep} cm  ·  37 receptores a {rec} m  ·  modelo simulado",
                    f"16 × Dayton PC68-4  ·  {sep} cm spacing  ·  37 receivers at {rec} m  ·  simulated model"),
    }
    c["normal"] = {
        "kicker": "1 kHz", "titulo": tr("Radiación sin control", "Uncontrolled radiation"),
        "frases": [tr("Los 16 altavoces reciben la misma señal, en fase.",
                      "All 16 drivers receive the same signal, in phase."),
                   tr("El haz sale a 90°, no hacia la zona brillante.",
                      "The beam leaves at 90°, not towards the bright zone.")],
        "formula": r"$q_i = q_0$" + tr("  para los 16 altavoces", "  for all 16 drivers"),
        "numero": st["normal"]["AC_dB"]["p50"], "unidad": "dB",
        "pie": tr("contraste: zona brillante frente a zona oscura", "contrast: bright zone versus dark zone")}
    c["pinv_nominal"] = {
        "kicker": tr("1 kHz · altavoces idénticos", "1 kHz · identical drivers"),
        "titulo": tr("Pressure matching sin regularizar", "Unregularized pressure matching"),
        "frases": [tr("Se buscan 16 señales: 1 Pa en la zona brillante, silencio fuera.",
                      "We look for 16 signals: 1 Pa in the bright zone, silence elsewhere."),
                   tr("Altavoces vecinos trabajan casi en oposición de fase y se cancelan.",
                      "Neighbouring drivers work almost in phase opposition and cancel out.")],
        "formula": (r"$\min_q\ \|Hq-p\|^2 \;\Rightarrow\; q = H^{+}p$"
                    + tr(f"     señales hasta +{es(pnom['drive_db'].max(), 0)} dB sobre la etapa 1",
                         f"     signals up to +{es(pnom['drive_db'].max(), 0)} dB above stage 1")),
        "numero": pnom["AC_dB"]["p50"], "unidad": "dB",
        "pie": tr("contraste con altavoces idénticos", "contrast with identical drivers"),
        "excursion": tr(f"Excursión pico pedida: {es(1000 * ex_pin, 0)} mm, {es(ex_pin / datos.ac.XMAX, 0)} veces Xmax",
                        f"Peak excursion required: {es(1000 * ex_pin, 0)} mm, {es(ex_pin / datos.ac.XMAX, 0)} times Xmax")}
    c["pinv_real"] = {
        "kicker": f"1 kHz · {reales}",
        "titulo": tr("El mismo filtro con altavoces reales", "The same filter with real drivers"),
        "frases": [tr(f"Cada altavoz real responde entre {es(g.min(), 2)} y {es(g.max(), 2)} veces el nominal.",
                      f"Each real driver responds between {es(g.min(), 2)} and {es(g.max(), 2)} times the nominal."),
                   tr("La cancelación falla: el residuo domina el campo.",
                      "Cancellation fails: the residual dominates the field.")],
        "formula": (rf"$\kappa(H) = {_sci_tex(kappa)}$" + f"     σ_Bl = {sbl} %     "
                    + tr(f"nivel en la zona brillante: {es(pin['bright_rms_pa_p50'], 0)} Pa en vez de 1 Pa",
                         f"bright-zone level: {es(pin['bright_rms_pa_p50'], 0)} Pa instead of 1 Pa")),
        "numero": pin["AC_dB"]["p50"], "unidad": "dB", "pie": med80,
        "rango": (pin["AC_dB"]["p5"], pin["AC_dB"]["p95"])}
    beta = 1e-3
    c["tikhonov_real"] = {
        "kicker": f"1 kHz · {reales}", "titulo": tr("Regularización de Tikhonov", "Tikhonov regularization"),
        "frases": [tr("Castigar las señales grandes reduce el residuo de la cancelación.",
                      "Penalizing large signals reduces the cancellation residual."),
                   tr("Pero el peso β se elige a mano.", "But the weight β is chosen by hand.")],
        "formula": (r"$\min_q\ \|Hq-p\|^2 + \beta\|q\|^2,\quad \beta = 10^{-3}$"
                    + tr(f"     señales {es(20 * np.log10(pnom['q_norm_1pa'] / tik['q_norm_1pa']), 0)} dB menores que con pinv",
                         f"     signals {es(20 * np.log10(pnom['q_norm_1pa'] / tik['q_norm_1pa']), 0)} dB smaller than with pinv")),
        "numero": tik["AC_dB"]["p50"], "unidad": "dB", "pie": med80,
        "rango": (tik["AC_dB"]["p5"], tik["AC_dB"]["p95"]), "beta": beta}
    c["robust_real"] = {
        "kicker": f"1 kHz · {reales}", "titulo": tr("Pressure matching robusto", "Robust pressure matching"),
        "frases": [tr("Minimiza el error promedio sobre la variabilidad de los altavoces.",
                      "It minimizes the average error over the driver variability."),
                   tr("La regularización sale de la dispersión de los altavoces, no de un ajuste.",
                      "The regularization comes from the driver spread, not from tuning.")],
        "formula": (r"$E\,\|H\,\mathrm{diag}(g)\,q-p\|^2 = \|\mu Hq-p\|^2 + s^2\sum_i \|h_i\|^2 |q_i|^2$"
                    f"     s = {es(100 * s1k, 0)} %     "
                    + tr(f"equivale a β ≈ {es(r['beta_eq'], 3)}  (mejor β a posteriori: {es(r['beta_oracle'], 3)})",
                         f"equivalent to β ≈ {es(r['beta_eq'], 3)}  (best β in hindsight: {es(r['beta_oracle'], 3)})")),
        "numero": rob["AC_dB"]["p50"], "unidad": "dB", "pie": med80,
        "rango": (rob["AC_dB"]["p5"], rob["AC_dB"]["p95"])}
    c["xmax_125"] = {
        "kicker": f"125 Hz · {reales}", "titulo": tr("Límite de excursión", "Excursion limit"),
        "frases": [tr(f"A 125 Hz la onda mide {es(lam125)} m, el doble del arreglo ({es(L)} m).",
                      f"At 125 Hz the wavelength is {es(lam125)} m, twice the array ({es(L)} m)."),
                   tr("Cada señal se acota: en el 95 % de los arreglos, ningún cono pasa Xmax.",
                      "Each signal is capped: in 95 % of the arrays, no cone exceeds Xmax.")],
        "formula": tr(f"Xmax = {es(1000 * datos.ac.XMAX)} mm (ficha técnica)     sin límite, 1 Pa exigiría "
                      f"{es(1000 * _x_libre(r), 1)} mm",
                      f"Xmax = {es(1000 * datos.ac.XMAX)} mm (datasheet)     without the limit, 1 Pa would need "
                      f"{es(1000 * _x_libre(r), 1)} mm"),
        "numero": x125["AC_dB"]["p50"], "unidad": "dB",
        "pie": tr(f"contraste mediano a 125 Hz · nivel {es(x125['bright_rms_pa_p50'], 2)} Pa",
                  f"median contrast at 125 Hz · level {es(x125['bright_rms_pa_p50'], 2)} Pa"),
        "rango": (x125["AC_dB"]["p5"], x125["AC_dB"]["p95"]),
        "excursion": tr(f"Excursión pico máxima del arreglo mostrado: {es(1000 * ex125['peak_max_m'], 2)} mm",
                        f"Maximum peak excursion of the array shown: {es(1000 * ex125['peak_max_m'], 2)} mm")}
    c["sigma"] = {
        "kicker": f"1 kHz · {reales}", "titulo": tr("Diseño final", "Final design"),
        "frases": [tr(f"Diseñado para la mayor dispersión simulada: σ_Bl = {sbl} %.",
                      f"Designed for the largest simulated spread: σ_Bl = {sbl} %."),
                   tr("Con altavoces más parejos rinde igual o mejor.",
                      "With better-matched drivers it performs as well or better.")],
        "formula": tr(f"mismo filtro, sin rediseñar, evaluado con σ_Bl = {sbl} · 10 · 5 · 2 %",
                      f"same filter, not redesigned, evaluated at σ_Bl = {sbl} · 10 · 5 · 2 %"),
        "numero": [s["AC_dB"]["p50"] for s in sig], "unidad": "dB",
        "pie": [tr("contraste mediano con σ_Bl = ", "median contrast with σ_Bl = ")
                + f"{es(100 * s['sigma_bl'], 1).replace(tr(',0', '.0'), '')} %" for s in sig]}
    c["fir"] = {
        "kicker": tr("pulso de banda ancha", "broadband pulse"), "titulo": tr("Filtros FIR", "FIR filters"),
        "frases": [tr("Cada altavoz recibe un FIR de 2048 coeficientes a 48 kHz.",
                      "Each driver receives a FIR filter of 2048 taps at 48 kHz."),
                   tr("Un pulso de banda ancha sale dirigido hacia 115°.",
                      "A broadband pulse is steered towards 115°.")],
        "formula": tr(f"latencia {es(1000 * frx['latency_s'])} ms     el contraste cambia como máximo "
                      f"{es(fir['fir_max_abs_dAC_dB'], 2)} dB frente al diseño ideal",
                      f"latency {es(1000 * frx['latency_s'])} ms     contrast changes by at most "
                      f"{es(fir['fir_max_abs_dAC_dB'], 2)} dB versus the ideal design"),
        "numero": fir["AC_dB"]["p50"], "unidad": "dB",
        "pie": tr("contraste del pulso, mediana de 80 arreglos", "pulse contrast, median of 80 arrays"),
        "rango": (fir["AC_dB"]["p5"], fir["AC_dB"]["p95"])}
    e_eq, e_no = es(100 * feq["pulse_err_p50"], 0), es(100 * fir["pulse_err_p50"], 0)
    c["fir_eq"] = {
        "kicker": tr("pulso de banda ancha", "broadband pulse"), "titulo": tr("Ecualización", "Equalization"),
        "frases": [tr("Una misma ganancia E(f) en los 16 filtros aplana el nivel.",
                      "One common gain E(f) in all 16 filters flattens the level."),
                   tr(f"El pulso llega con {e_eq} % de error; sin ecualizar, {e_no} %.",
                      f"The pulse arrives with {e_eq} % error; without equalization, {e_no} %.")],
        "formula": tr(f"nivel {es(min(lv_eq), 2)}–{es(max(lv_eq), 2)} Pa de 200 Hz a 4 kHz     costo: contraste del "
                      f"pulso {es(fir['AC_dB']['p50'])} → {es(feq['AC_dB']['p50'])} dB, entrada máxima "
                      f"{es(feq['max_input_pa']['fir'], 2)} → {es(feq['max_input_pa']['fir_eq'], 2)} Pa",
                      f"level {es(min(lv_eq), 2)}–{es(max(lv_eq), 2)} Pa from 200 Hz to 4 kHz     cost: pulse contrast "
                      f"{es(fir['AC_dB']['p50'])} → {es(feq['AC_dB']['p50'])} dB, maximum input "
                      f"{es(feq['max_input_pa']['fir'], 2)} → {es(feq['max_input_pa']['fir_eq'], 2)} Pa"),
        "numero": 100 * feq["pulse_err_p50"], "unidad": "%", "nd": 0,
        "pie": tr("error del pulso en la zona brillante (mediana)", "pulse error in the bright zone (median)")}
    d_rob = es(20 * np.log10(pnom["q_norm_1pa"] / rob["q_norm_1pa"]), 0)
    s_lo, s_hi = es(min(s["AC_dB"]["p50"] for s in sig)), es(max(s["AC_dB"]["p50"] for s in sig))
    xm = es(1000 * datos.ac.XMAX)
    c["resumen"] = {
        "titulo": tr(f"De {es(pin['AC_dB']['p50'])} a {es(rob['AC_dB']['p50'])} dB con altavoces reales",
                     f"From {es(pin['AC_dB']['p50'])} to {es(rob['AC_dB']['p50'])} dB with real drivers"),
        "lineas": [f"pinv {_db(pin['AC_dB']['p50'])}  →  Tikhonov {_db(tik['AC_dB']['p50'])}  →  "
                   + tr("robusto", "robust") + f" {_db(rob['AC_dB']['p50'])}  (1 kHz)",
                   tr(f"Señales {d_rob} dB menores que con pinv, al mismo nivel.",
                      f"Signals {d_rob} dB smaller than with pinv, at the same level."),
                   tr(f"A 125 Hz, en el 95 % de los arreglos ningún cono pasa Xmax ({xm} mm).",
                      f"At 125 Hz, in 95 % of the arrays no cone exceeds Xmax ({xm} mm)."),
                   tr(f"Con FIR y ecualización, error del pulso {e_eq} %.",
                      f"With FIR and equalization, pulse error {e_eq} %."),
                   tr(f"Con altavoces más parejos: {s_lo}–{s_hi} dB.",
                      f"With better-matched drivers: {s_lo}–{s_hi} dB.")]}
    return c


def _x_libre(r: dict) -> float:
    import json
    free = json.loads((datos.ABF_ROOT / "results" / "diseno_pc68" / "diseno.json").read_text(encoding="utf-8"))
    return free["performance"][free["f_Hz"].index(125.0)]["at_target"]["excursion_p95_max_unit_m"]


def palabras(frase: str) -> int:
    return len([w for w in frase.replace("·", " ").split() if any(ch.isalnum() for ch in w)])
