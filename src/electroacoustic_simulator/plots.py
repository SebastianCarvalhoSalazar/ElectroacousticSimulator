"""Figuras Plotly del visualizador (funciones puras: datos → figura).

Convención común a los tres repositorios (mismos colores que las figuras de AcousticBeamforming
y AcousticSourceModeling):

* Medición: negro, trazo grueso y debajo, para que el modelo nunca la oculte.
* Modelo principal: azul; comparación: naranja.
* Métodos de diseño, color fijo por método: PM (pinv) azul, PM Tikhonov naranja, PM robusto
  verde, ACC amarillo.
* Escalas continuas (mapa de SPL, posición del altavoz): jet, la de las figuras de la tesis,
  con barra de color y valores en el hover.

Ejes y rejilla recesivos; leyenda debajo de la gráfica, solo con ≥ 2 series; hover en todas las trazas.
"""

from __future__ import annotations

import numpy as np
import plotly.graph_objects as go

BLUE, ORANGE, AQUA, YELLOW = "#257de0", "#f47230", "#00b894", "#f2a600"
INK, INK2, GRID, MEAS = "#191919", "#666666", "#e6e6e6", "#333333"
# jet de MATLAB/Matplotlib muestreado en 17 puntos (matplotlib.colormaps["jet"])
JET_HEX = ["#000080", "#0000c8", "#0000ff", "#0040ff", "#0080ff", "#00c0ff", "#16ffe1", "#49ffad", "#7dff7a",
           "#b1ff46", "#e4ff13", "#ffd000", "#ff9400", "#ff5900", "#ff1e00", "#c40000", "#800000"]
JET = [[i / (len(JET_HEX) - 1), c] for i, c in enumerate(JET_HEX)]
F_TICKS = [10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000]


def _base(title: str, ytitle: str, logx: bool = True, height: int = 400) -> go.Figure:
    fig = go.Figure()
    fig.update_layout(
        title=dict(text=title, font=dict(size=15, color=INK)), height=height, margin=dict(l=60, r=20, t=50, b=95),
        plot_bgcolor="white", paper_bgcolor="white", font=dict(color=INK2, size=12), hovermode="x unified",
        legend=dict(orientation="h", yanchor="top", y=-0.25, xanchor="left", x=0),
    )
    fig.update_xaxes(title="Frecuencia [Hz]" if logx else None, type="log" if logx else "linear", gridcolor=GRID,
                     zeroline=False, linecolor="#bbbbbb", tickvals=F_TICKS if logx else None,
                     ticktext=[f"{t // 1000}k" if t >= 1000 else str(t) for t in F_TICKS] if logx else None)
    fig.update_yaxes(title=ytitle, gridcolor=GRID, zeroline=False, linecolor="#bbbbbb")
    return fig


def _line(fig, x, y, name, color, dash=None, width=2, showlegend=True, hover="%{y:.3g}", opacity=1.0):
    fig.add_trace(go.Scatter(x=x, y=y, name=name, mode="lines", showlegend=showlegend, opacity=opacity,
                             line=dict(color=color, width=width, dash=dash), hovertemplate=hover + f"<extra>{name}</extra>"))


def _band(fig, x, lo, hi, color, name):
    fig.add_trace(go.Scatter(x=np.concatenate([x, x[::-1]]), y=np.concatenate([hi, lo[::-1]]), fill="toself",
                             fillcolor=_rgba(color, 0.15), line=dict(width=0), hoverinfo="skip", showlegend=False,
                             name=name))


def _shade(fig, x0, x1, text, top=True) -> None:
    """Franja sombreada con rótulo en un eje x logarítmico.

    ``add_vrect(annotation_text=…)`` no sirve aquí: en ejes log Plotly ubica las anotaciones en
    log10(x), así que el rótulo quedaría fuera del gráfico.
    """
    fig.add_vrect(x0=x0, x1=x1, fillcolor="#f2f2f2", line_width=0, layer="below")
    fig.add_annotation(x=np.log10(x0), xref="x", xanchor="left", y=1 if top else 0, yref="y domain",
                       yanchor="top" if top else "bottom", text=text, showarrow=False, font=dict(color=INK2, size=11))


def _hline_log(fig, y, text) -> None:
    """Línea horizontal con rótulo en un eje y logarítmico (mismo problema que ``_shade``)."""
    fig.add_hline(y=y, line=dict(color=INK2, dash="dash", width=1))
    fig.add_annotation(x=1, xref="x domain", xanchor="right", y=np.log10(y), yref="y", yanchor="bottom",
                       text=text, showarrow=False, font=dict(color=INK2, size=11))


def _log_y(fig, *values) -> None:
    """Eje y logarítmico con marcas 1-2-5 legibles (Plotly etiqueta mal los rangos cortos)."""
    v = np.concatenate([np.ravel(np.asarray(x, float)) for x in values if x is not None])
    v = v[np.isfinite(v) & (v > 0)]
    if v.size == 0:
        fig.update_yaxes(type="log")
        return
    lo, hi = np.floor(np.log10(v.min())), np.ceil(np.log10(v.max()))
    mult = (1,) if hi - lo > 3 else (1, 2, 5)
    ticks = [m * 10.0 ** e for e in np.arange(lo, hi + 1) for m in mult]
    ticks = [t for t in ticks if v.min() / 2.5 <= t <= v.max() * 2.5]
    fig.update_yaxes(type="log", tickvals=ticks, ticktext=[np.format_float_positional(t, trim="-") for t in ticks])


def _rgba(hex_color: str, a: float) -> str:
    h = hex_color.lstrip("#")
    return f"rgba({int(h[0:2], 16)},{int(h[2:4], 16)},{int(h[4:6], 16)},{a})"


def _ref(fig, ref, transform, hover) -> bool:
    """Curva de comparación ``ref = (f, valores, rótulo)`` en naranja discontinuo; devuelve si se dibujó."""
    if ref is None:
        return False
    _line(fig, ref[0], transform(np.asarray(ref[1])), ref[2], ORANGE, dash="dash", width=1.5, hover=hover)
    return True


def impedance(f, ze, f_meas=None, z_meas=None, label="Modelo", ref=None) -> go.Figure:
    fig = _base("Impedancia eléctrica |Ze|", "|Ze| [Ω]")
    if f_meas is not None:
        _line(fig, f_meas, np.abs(z_meas), "Medición (REW)", MEAS, width=3, opacity=0.85)
    has_ref = _ref(fig, ref, np.abs, "%{y:.3g}")
    _line(fig, f, np.abs(ze), label, BLUE, width=1.5, showlegend=f_meas is not None or has_ref)
    return fig


def phase(f, ze, f_meas=None, z_meas=None, label="Modelo", ref=None) -> go.Figure:
    fig = _base("Fase de Ze", "Fase [°]")
    if f_meas is not None:
        _line(fig, f_meas, np.degrees(np.angle(z_meas)), "Medición (REW)", MEAS, width=3, opacity=0.85)
    has_ref = _ref(fig, ref, lambda z: np.degrees(np.angle(z)), "%{y:.3g}")
    _line(fig, f, np.degrees(np.angle(ze)), label, BLUE, width=1.5, showlegend=f_meas is not None or has_ref)
    return fig


def spl(f, level, r, vg, label="SPL", ref=None, baffle="pantalla infinita") -> go.Figure:
    fig = _base(f"Presión en el eje a {r:g} m, {vg:g} V RMS ({baffle})", "SPL [dB re 20 µPa]")
    has_ref = _ref(fig, ref, lambda y: y, "%{y:.1f} dB")
    _line(fig, f, level, label, BLUE, showlegend=has_ref, hover="%{y:.1f} dB")
    return fig


def excursion(f, x, xmax=None, label="Excursión", ref=None) -> go.Figure:
    fig = _base("Excursión pico del diafragma", "Excursión pico [mm]")
    has_ref = _ref(fig, ref, lambda y: 1000 * y, "%{y:.3g} mm")
    _line(fig, f, 1000 * x, label, BLUE, showlegend=has_ref, hover="%{y:.3g} mm")
    _log_y(fig, 1000 * np.asarray(x), None if ref is None else 1000 * np.asarray(ref[1]),
           None if not xmax else [1000 * xmax])
    if xmax:
        _hline_log(fig, 1000 * xmax, f"Xmax {1000 * xmax:g} mm")
    return fig


def tube_comparison(f, model_db, meas_db, title, band=None, offset=0.0) -> go.Figure:
    fig = _base(title, "Nivel [dB re 20 µPa]")
    if band:
        _shade(fig, band[0], band[1], "banda confiable de la fuente", top=False)
    _line(fig, f, meas_db, "Medición", MEAS, width=2, opacity=0.85, hover="%{y:.1f} dB")
    _line(fig, f, model_db - offset, "Modelo" + (" (sin desfase medio)" if offset else ""), BLUE, width=1.5,
          hover="%{y:.1f} dB")
    fig.update_xaxes(range=[np.log10(20), np.log10(3200)])
    return fig


BASELINE_LABEL = "Filtro sin límites, escalado"
METHOD_LABEL = {"robust": "PM robusto", "tikhonov": "PM Tikhonov", "pinv": "PM (pinv)", "acc": "ACC"}
METHOD_COLOR = {"pinv": BLUE, "tikhonov": ORANGE, "robust": AQUA, "acc": YELLOW}  # como en AcousticBeamforming


def contrast(design) -> go.Figure:
    fig = _base("Contraste acústico con fuentes reales (mediana y percentiles 5–95)", "Contraste [dB]")
    f = design.f
    series = {design.report["method"]: design.performance, **design.comparison}
    for m, perf in series.items():
        a = [e["actual"]["AC_dB"] for e in perf]
        _band(fig, f, np.array([x["p5"] for x in a]), np.array([x["p95"] for x in a]), METHOD_COLOR[m], METHOD_LABEL[m])
        _line(fig, f, [x["p50"] for x in a], METHOD_LABEL[m], METHOD_COLOR[m], hover="%{y:.1f} dB")
    if design.report.get("enforce_limits"):
        _line(fig, f, [e["bounded"]["baseline_scaled"]["AC_dB"]["p50"] for e in design.performance],
              BASELINE_LABEL, INK2, dash="dash", width=1.5, hover="%{y:.1f} dB")
    _alias(fig, design)
    fig.update_xaxes(range=[np.log10(f.min() * 0.9), np.log10(f.max() * 1.1)])
    return fig


def level(design) -> go.Figure:
    fig = _base("Nivel logrado en la zona brillante (mediana, fuentes reales)", "Nivel [Pa RMS]")
    f = design.f
    _line(fig, f, [e["actual"]["bright_rms_pa"]["p50"] for e in design.performance],
          METHOD_LABEL[design.report["method"]], METHOD_COLOR[design.report["method"]], hover="%{y:.3g} Pa")
    enforced = bool(design.report.get("enforce_limits"))
    if enforced:
        _line(fig, f, [e["bounded"]["baseline_scaled"]["bright_rms_pa"]["p50"] for e in design.performance],
              BASELINE_LABEL, INK2, dash="dash", width=1.5, hover="%{y:.3g} Pa")
    fig.add_hline(y=design.report["target_pa"], line=dict(color=INK2, dash="dash", width=1),
                  annotation_text="objetivo", annotation_font_color=INK2)
    _alias(fig, design)
    fig.update_xaxes(range=[np.log10(f.min() * 0.9), np.log10(f.max() * 1.1)])
    fig.update_layout(showlegend=enforced)
    return fig


def drive_at_target(design, quantity: str) -> go.Figure:
    f = design.f
    enforced = bool(design.report.get("enforce_limits"))
    when = "del filtro diseñado (límites impuestos)" if enforced else "para el nivel objetivo"
    if quantity == "voltage":
        y = [e["voltage_max_rms"] if enforced else e["at_target"]["voltage_max_rms"] for e in design.performance]
        fig = _base(f"Tensión máxima por altavoz {when}", "Tensión [V RMS]")
        lim, unit, scale = design.report["limits"].get("voltage_rms"), "V", 1.0
        hover = "%{y:.3g} V"
    else:
        y = [1000 * (e["excursion_peak_m"]["p95_max_unit"] if enforced else e["at_target"]["excursion_p95_max_unit_m"])
             for e in design.performance]
        fig = _base(f"Excursión pico (p95) {when}", "Excursión [mm]")
        lim, unit, scale = design.report["limits"].get("xmax_m"), "mm", 1000.0
        hover = "%{y:.3g} mm"
    _line(fig, f, y, "valor", METHOD_COLOR[design.report["method"]], showlegend=False, hover=hover)
    _log_y(fig, y, None if not lim else [scale * lim])
    if lim:
        _hline_log(fig, scale * lim, f"límite {scale * lim:g} {unit}")
    _alias(fig, design)
    fig.update_xaxes(range=[np.log10(f.min() * 0.9), np.log10(f.max() * 1.1)])
    return fig


def _alias(fig, design):
    fa = design.report.get("f_spatial_alias_Hz")
    if fa and fa < design.f.max():
        _shade(fig, fa, design.f.max() * 1.1, "aliasing espacial", top=False)


def field(fm, sources, receivers, bright, title) -> go.Figure:
    finite = fm.spl[np.isfinite(fm.spl)]
    zmax = float(np.max(finite))
    fig = go.Figure(go.Heatmap(x=fm.x, y=fm.y, z=fm.spl, zmin=zmax - 40, zmax=zmax, colorscale=JET,
                               colorbar=dict(title="SPL [dB]", dtick=5),
                               hovertemplate="x %{x:.2f} m<br>y %{y:.2f} m<br>%{z:.1f} dB<extra></extra>"))
    # marcadores en blanco y negro: se distinguen sobre cualquier color de jet
    fig.add_trace(go.Scatter(x=sources[:, 0], y=sources[:, 1], mode="markers", name="Altavoces",
                             marker=dict(color=INK, size=8, symbol="square", line=dict(color="white", width=1)),
                             hovertemplate="altavoz<extra></extra>"))
    fig.add_trace(go.Scatter(x=receivers[~bright, 0], y=receivers[~bright, 1], mode="markers", name="Zona oscura",
                             marker=dict(color=INK, size=7, line=dict(color="white", width=1.5)),
                             hovertemplate="receptor (oscura)<extra></extra>"))
    fig.add_trace(go.Scatter(x=receivers[bright, 0], y=receivers[bright, 1], mode="markers", name="Zona brillante",
                             marker=dict(color="white", size=13, symbol="star", line=dict(color=INK, width=1.5)),
                             hovertemplate="receptor (brillante)<extra></extra>"))
    fig.update_layout(title=dict(text=title, font=dict(size=15, color=INK)), height=460, plot_bgcolor="white",
                      margin=dict(l=60, r=20, t=50, b=50), font=dict(color=INK2, size=12),
                      legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="right", x=1.0))
    fig.update_xaxes(title="x [m]", scaleanchor="y", scaleratio=1, showgrid=False, zeroline=False,
                     range=[fm.x[0], fm.x[-1]], constrain="domain")
    fig.update_yaxes(title="y [m] (delante de la pantalla)", showgrid=False, zeroline=False,
                     range=[0, fm.y[-1]], constrain="domain")
    return fig


def fir_coefficients(d) -> go.Figure:
    """Coeficientes por altavoz, color jet según la posición en el arreglo (barra de color).

    Eje de tiempo inicial: la ventana alrededor de la latencia con el 99,9 % de la energía
    (se puede alejar con el zoom de Plotly para ver los 2048 coeficientes).
    """
    from acoustic_beamforming.fir import energy_window

    t_ms = 1000 * np.arange(d.h.shape[0]) / d.spec.fs
    n = d.h.shape[1]
    t0, t1, ein = energy_window(d.h, d.spec.fs)
    fig = _base(f"Coeficientes del FIR ({n} altavoces, {d.spec.taps} coeficientes)", "h [V/Pa]", logx=False)
    for j in range(n):
        c = _jet(j / max(n - 1, 1))
        fig.add_trace(go.Scatter(x=t_ms, y=d.h[:, j], mode="lines", showlegend=False, opacity=0.85,
                                 line=dict(color=c, width=1), name=f"altavoz {j + 1}",
                                 hovertemplate="%{y:.3g} V/Pa<extra>altavoz " + str(j + 1) + "</extra>"))
    # traza auxiliar invisible solo para mostrar la barra de color (posición del altavoz)
    fig.add_trace(go.Scatter(x=[None], y=[None], mode="markers", showlegend=False, hoverinfo="skip",
                             marker=dict(color=[1, n], cmin=1, cmax=n, colorscale=JET, showscale=True,
                                         colorbar=dict(title="altavoz", tickvals=[1, (n + 1) // 2, n], thickness=12))))
    fig.update_xaxes(title=f"Tiempo [ms] (ventana con el {100 * ein:.1f} % de la energía)", range=[t0, t1])
    fig.update_layout(hovermode="closest")
    return fig


def _jet(x: float) -> str:
    """Color de jet en x ∈ [0, 1], interpolado linealmente entre las 17 muestras de JET_HEX."""
    k = x * (len(JET_HEX) - 1)
    i = min(int(k), len(JET_HEX) - 2)
    a, b = (np.array([int(h.lstrip("#")[s:s + 2], 16) for s in (0, 2, 4)]) for h in JET_HEX[i:i + 2])
    r, g, bl = np.round(a + (k - i) * (b - a)).astype(int)
    return f"#{r:02x}{g:02x}{bl:02x}"


def fir_vs_ideal(d, key: str) -> go.Figure:
    """Contraste o nivel del FIR (cada bin y por tercio de octava) frente al diseño ideal por frecuencia."""
    r = d.report
    e0, e1, e2, e3 = r["fir"]["edges_Hz"]
    ib = [b for b in r["bins"] if "actual" in b and e1 <= b["f_Hz"] <= e2]
    f = np.array([b["f_Hz"] for b in ib])
    if key == "AC_dB":
        fig = _base("Contraste acústico del FIR (mediana, fuentes reales)", "Contraste [dB]")
        unit, fmt = "dB", "%{y:.1f} dB"
        _band(fig, f, np.array([b["actual"][key]["p5"] for b in ib]), np.array([b["actual"][key]["p95"] for b in ib]),
              BLUE, "FIR")
    else:
        fig = _base("Nivel en la zona brillante por Pa de entrada (mediana)", "Nivel [Pa]")
        unit, fmt = "Pa", "%{y:.3g} Pa"
    _line(fig, f, [b["actual"][key]["p50"] for b in ib], "FIR, cada bin", BLUE, width=1.5, hover=fmt)
    sq = dict(color=INK, size=7, symbol="square")
    if r["check"]:
        # misma frecuencia en ambos: el FIR evaluado en el centro de cada tercio frente al diseño ideal allí
        fig.add_trace(go.Scatter(x=[c["f_Hz"] for c in r["check"]], y=[c["fir"][key]["p50"] for c in r["check"]],
                                 mode="markers", name="FIR, centro de tercio de octava", marker=sq,
                                 hovertemplate=fmt + "<extra>FIR, centro de tercio</extra>"))
        fig.add_trace(go.Scatter(x=[c["f_Hz"] for c in r["check"]], y=[c["ideal"][key]["p50"] for c in r["check"]],
                                 mode="markers", name="diseño ideal en esa frecuencia",
                                 marker=dict(color=ORANGE, size=11, symbol="circle-open", line=dict(width=2)),
                                 hovertemplate=fmt + "<extra>ideal</extra>"))
    else:
        fig.add_trace(go.Scatter(x=[b["fc_Hz"] for b in r["third_octaves"]], y=[b[key]["p50"] for b in r["third_octaves"]],
                                 mode="markers", name="FIR, promedio por tercio (espectro plano)", marker=sq,
                                 hovertemplate=fmt + "<extra>FIR, promedio por tercio</extra>"))
    eq = r.get("eq")
    if eq and key == "bright_rms_pa":
        _line(fig, [e1 * 0.9, e2 * 1.1], [eq["target_pa"]] * 2, "objetivo ecualizado", INK2, dash="dot", width=1,
              hover="%{y:.3g} Pa")
        fig.add_vline(x=eq["low_hz"], line=dict(color=INK2, dash="dash", width=1))
        fig.add_annotation(x=np.log10(eq["low_hz"]), xref="x", xanchor="left", y=0, yref="y domain",
                           yanchor="bottom", text=f" ecualizado desde {eq['low_hz']:g} Hz", showarrow=False,
                           font=dict(color=INK2, size=11))
    fig.update_xaxes(range=[np.log10(e1 * 0.9), np.log10(e2 * 1.1)])
    return fig


def fir_magnitude(d) -> go.Figure:
    """|H| máxima entre altavoces, en dB respecto al máximo en banda, de 10 Hz a fs/2."""
    from acoustic_beamforming.fir import fir_response

    r = d.report
    e0, e1, e2, e3 = r["fir"]["edges_Hz"]
    ff = np.geomspace(10, d.spec.fs / 2, 2000)
    mag = np.abs(fir_response(d.h, ff, d.spec.fs)).max(axis=1)
    ref = max(b["voltage_max_V_per_Pa"] for b in r["bins"] if e1 <= b["f_Hz"] <= e2)
    y = 20 * np.log10(np.maximum(mag / ref, 1e-12))
    fig = _base("Respuesta en magnitud del FIR (máxima entre altavoces)", "dB re máximo en banda")
    _line(fig, ff, y, "FIR", BLUE, showlegend=False, hover="%{y:.1f} dB")
    _shade(fig, e0, e1, "transición", top=False)
    _shade(fig, e2, e3, "transición", top=False)
    fig.update_yaxes(range=[-120, 6])
    fig.update_xaxes(range=[1, np.log10(d.spec.fs / 2)])
    return fig
