"""Textos en pantalla, en español y en inglés. Toda cifra sale de los resúmenes publicados (``datos.Datos``).

Solo cambian el idioma y el separador decimal (coma en español, punto en inglés): las cifras son las mismas.
Cada línea tiene como máximo 15 palabras (lo comprueba el test).
"""

from __future__ import annotations

import numpy as np

IDIOMAS = ("es", "en")


def num(x, nd=1, lang="es"):
    """Número con ``nd`` decimales, signo menos tipográfico, sin «−0» y con el separador del idioma."""
    x = round(float(x), nd) + 0.0
    s = f"{x:.{nd}f}".replace("-", "−")
    return s.replace(".", ",") if lang == "es" else s


def _g(x, lang):
    s = f"{x:g}".replace("-", "−")
    return s.replace(".", ",") if lang == "es" else s


def _t(lang, es, en):
    return en if lang == "en" else es


def _ac(m, lang):
    a = m["contraste_dB"]
    return f"{num(a['p50'], 1, lang)} dB", f"p5–p95: {num(a['p5'], 1, lang)} – {num(a['p95'], 1, lang)} dB"


def fijos(D, lang: str) -> dict:
    """Textos que no cambian con el cuadro."""
    T = lambda es, en: _t(lang, es, en)  # noqa: E731
    cfg, cap, rs = D.cfg, D.cap["casos"], D.resumen
    m = cfg["matriz"]
    n = m["nx"] * m["nz"]
    sep = _g(m["separacion_m"] * 1000, lang)
    sbl = num(100 * D.sigma_rel["bl"], 1, lang)
    R = _g(D.R, lang)
    ev = cfg["evaluacion"]
    b, o = cfg["brillante"], cfg["oscura"]
    p50, dd = rs["contraste_p50_dB"], rs["dif_deg"]
    rj = cap["rejilla"]
    s1k = num(rs["ganancia_1kHz"]["s"], 2, lang)
    return {
        "cabecera": [T("Dirigir el sonido con una matriz de altavoces",
                       "Steering sound with a loudspeaker matrix"),
                     T(f"Matriz {m['nx']} × {m['nz']} de Dayton PC68-4  ·  {sep} mm  ·  simulación, no medición",
                       f"{m['nx']} × {m['nz']} matrix of Dayton PC68-4  ·  {sep} mm  ·  simulation, not measurement")],
        "titulo": [T("Un haz de sonido\nque se dirige a voluntad", "A beam of sound\nsteered at will"),
                   T(f"{n} altavoces, un filtro por altavoz.", f"{n} loudspeakers, one filter each.")],
        "leyenda": [T(f"Planos: presión instantánea × r/{R} m, relativa a la zona brillante",
                      f"Planes: instantaneous pressure × r/{R} m, relative to the bright zone"),
                    T(f"Cúpula: nivel a {R} m (dB, relativo a la zona brillante)",
                      f"Dome: level at {R} m (dB, relative to the bright zone)"),
                    T("Simulación, no medición: pantalla infinita, sin sala ni acoplamiento mutuo.",
                      "Simulation, not measurement: infinite baffle, no room, no mutual coupling."),
                    T("Cámara lenta: un ciclo dura 1 s. Cada estado es estacionario.",
                      "Slow motion: one cycle lasts 1 s. Each state is steady."),
                    T("Sin dato a menos de 15 cm de la pantalla.", "No data closer than 15 cm to the baffle.")],
        "tarjetas": [T("Teoría", "Theory"), T("Filtros", "Filters"), T("Resultado", "Result"),
                     T("Flecha: amplitud y fase del filtro. Color: velocidad del cono.",
                       "Arrow: filter amplitude and phase. Colour: cone velocity."),
                     T("vista de frente  ·  φ + →", "front view  ·  φ + →"),
                     T("vista desde detrás  ·  ← φ +", "rear view  ·  ← φ +")],
        "excursion": [T(f"Excursión p95 para 1 Pa a {R} m", f"p95 excursion for 1 Pa at {R} m"),
                      f"Xmax {_g(D.xmax_mm, lang)} mm"],
        "cierre": [T("Resumen", "Summary"),
                   T(f"Un altavoz a 1 kHz: casi omnidireccional ({num(cap['piston']['nivel_rel_eje_dB']['90'], 2, lang)} dB a 90°).",
                     f"One driver at 1 kHz: almost omnidirectional ({num(cap['piston']['nivel_rel_eje_dB']['90'], 2, lang)} dB at 90°)."),
                   T(f"La matriz forma el haz; por encima de {num(rj['f_max_sin_rejilla_Hz'] / 1000, 2, lang)} kHz aparecen lóbulos de rejilla.",
                     f"The matrix forms the beam; above {num(rj['f_max_sin_rejilla_Hz'] / 1000, 2, lang)} kHz grating lobes appear."),
                   T(f"Sin robustez: {num(cap['sin_robustez']['contraste_dB']['p50'], 1, lang)} dB con unidades reales; robusto: {num(cap['robusto_1000']['contraste_dB']['p50'], 1, lang)} dB.",
                     f"Non-robust: {num(cap['sin_robustez']['contraste_dB']['p50'], 1, lang)} dB with real units; robust: {num(cap['robusto_1000']['contraste_dB']['p50'], 1, lang)} dB."),
                   T(f"Recorrido completo: contraste mediano de {num(p50['min'], 1, lang)} a {num(p50['max'], 1, lang)} dB.",
                     f"Full path: median contrast from {num(p50['min'], 1, lang)} to {num(p50['max'], 1, lang)} dB."),
                   T(f"Máximo a {num(dd['mediana'], 1, lang)}° de lo pedido (mediana); {num(dd['max'], 1, lang)}° como máximo.",
                     f"Peak {num(dd['mediana'], 1, lang)}° from the request (median); {num(dd['max'], 1, lang)}° at most.")],
        "zonas": [T(f"Brillante: {1 + b['n_anillo']} puntos a {_g(b['radio_anillo_deg'], lang)}° de la dirección pedida.",
                    f"Bright: {1 + b['n_anillo']} points within {_g(b['radio_anillo_deg'], lang)}° of the request."),
                  T(f"Oscura: {o['n_puntos_hemisferio']} direcciones a más de {_g(o['exclusion_deg'], lang)}°.",
                    f"Dark: {o['n_puntos_hemisferio']} directions beyond {_g(o['exclusion_deg'], lang)}°."),
                  T(f"Evaluación: {D.n_eval} arreglos simulados, {ev['n_puntos_hemisferio']} direcciones.",
                    f"Evaluation: {D.n_eval} simulated arrays, {ev['n_puntos_hemisferio']} directions."),
                  T(f"Brillante ≤ {_g(ev['brillante_deg'], lang)}°, oscura ≥ {_g(ev['oscura_deg'], lang)}° de la pedida.",
                    f"Bright ≤ {_g(ev['brillante_deg'], lang)}°, dark ≥ {_g(ev['oscura_deg'], lang)}° from the request.")],
        "s1k": s1k, "sbl": sbl,
    }


def capitulo(D, lang: str, cid: str, paso: int) -> dict:
    """Rótulo, teoría (ecuación mathtext + línea) y resultado de un paso de capítulo."""
    T = lambda es, en: _t(lang, es, en)  # noqa: E731
    cap = D.cap["casos"]
    F = fijos(D, lang)
    c = D.fis.c
    out = {"titulo": "", "sub": "", "ecuacion": "", "teoria": [], "resultado": []}
    deg = "°"
    if cid == "problema":
        out.update(titulo=T("El problema", "The problem"),
                   sub=T("Sonido hacia una dirección, silencio en el resto.", "Sound towards one direction, silence elsewhere."),
                   ecuacion=r"$AC = 10\,\log_{10}\,\frac{\langle |p_b|^2 \rangle}{\langle |p_d|^2 \rangle}$",
                   teoria=[T("Contraste: nivel medio brillante frente a oscuro, en dB.",
                             "Contrast: mean bright level over mean dark level, in dB.")],
                   resultado=F["zonas"])
    elif cid == "piston":
        m = cap["piston"]
        out.update(titulo=T("Un altavoz", "One loudspeaker"),
                   sub=T("A 1 kHz radia casi igual en todas direcciones.", "At 1 kHz it radiates almost equally everywhere."),
                   ecuacion=r"$p = \frac{j\omega\rho U\, e^{-jkr}}{2\pi r}\;\frac{2J_1(ka\,\sin\theta)}{ka\,\sin\theta}$",
                   teoria=[T("Pistón en pantalla infinita, campo lejano.", "Piston in an infinite baffle, far field."),
                           T(f"ka = {num(m['ka'], 2, lang)}: mucho menor que 1, casi omnidireccional.",
                             f"ka = {num(m['ka'], 2, lang)}: much less than 1, almost omnidirectional.")],
                   resultado=[T(f"Nivel a 90°: {num(m['nivel_rel_eje_dB']['90'], 2, lang)} dB respecto del eje",
                                f"Level at 90°: {num(m['nivel_rel_eje_dB']['90'], 2, lang)} dB re on-axis"),
                              T(f"Contraste hacia 40°: {num(m['contraste_dB'], 1, lang)} dB",
                                f"Contrast towards 40°: {num(m['contraste_dB'], 1, lang)} dB")])
    elif cid == "superposicion":
        k = ("en_fase", "retardo_suma")[paso]
        m = cap[k]
        ac, rng = _ac(m, lang)
        out.update(titulo=T("Superposición", "Superposition"),
                   sub=(T("En fase: las 64 ondas se suman al frente.", "In phase: the 64 waves add up straight ahead."),
                        T("Retardo y suma: un gradiente de fase inclina el haz.",
                          "Delay and sum: a phase gradient tilts the beam."))[paso],
                   ecuacion=(r"$p(\mathbf{x}) = \sum_i H_i(\mathbf{x})\,U_i$" if paso == 0 else
                             r"$w_i = e^{-jk\,\mathbf{u}_0\cdot\mathbf{x}_i}$"),
                   teoria=[(T("Medio lineal: las presiones de cada altavoz se suman.",
                              "Linear medium: the pressures of all drivers add up."),
                            T("Cada altavoz se adelanta lo que su onda se atrasa.",
                              "Each driver leads by what its wave lags."))[paso]],
                   resultado=[T(f"Contraste hacia {num(m['pico']['phi'] if paso == 0 else 40, 0, lang)}°: {ac}",
                                f"Contrast towards {num(m['pico']['phi'] if paso == 0 else 40, 0, lang)}°: {ac}"), rng,
                              T(f"Ancho del haz a −3 dB: {num(m['ancho_3dB_horizontal_deg'], 0, lang)}{deg}",
                                f"Beam width at −3 dB: {num(m['ancho_3dB_horizontal_deg'], 0, lang)}{deg}")])
    elif cid == "limites":
        f = D.cfg_cap["frecuencias_Hz"][paso]
        m = cap[f"robusto_{f:g}"]
        ac, rng = _ac(m, lang)
        rj = cap["rejilla"]
        lam = c / f
        ap = D.cfg["matriz"]["nx"] * D.cfg["matriz"]["separacion_m"]
        subs = [T(f"{_g(f, lang)} Hz: la matriz es pequeña frente a la longitud de onda.",
                  f"{_g(f, lang)} Hz: the matrix is small compared with the wavelength."),
                T(f"{_g(f, lang)} Hz: el haz apunta donde se pide.", f"{_g(f, lang)} Hz: the beam points where requested."),
                T(f"{_g(f, lang)} Hz: aparece un lóbulo de rejilla.", f"{_g(f, lang)} Hz: a grating lobe appears.")]
        teo = [[T(f"Apertura {num(ap, 2, lang)} m frente a λ = {num(lam, 2, lang)} m: haz ancho.",
                  f"Aperture {num(ap, 2, lang)} m against λ = {num(lam, 2, lang)} m: wide beam.")],
               [T(f"Sin lóbulos de rejilla hasta {num(rj['f_max_sin_rejilla_Hz'] / 1000, 2, lang)} kHz hacia 40°.",
                  f"No grating lobes up to {num(rj['f_max_sin_rejilla_Hz'] / 1000, 2, lang)} kHz towards 40°.")],
               [T(f"Predicho en {num(rj['phi_rejilla_deg'][f'{f:g}'] or 0, 1, lang)}°: H no distingue esa dirección de 40°.",
                  f"Predicted at {num(rj['phi_rejilla_deg'][f'{f:g}'] or 0, 1, lang)}°: H cannot tell it from 40°.")]]
        res = [T(f"Contraste: {ac}", f"Contrast: {ac}"), rng,
               T(f"Máximo simulado: φ {num(m['pico']['phi'], 0, lang)}° (pedido 40°)",
                 f"Simulated peak: φ {num(m['pico']['phi'], 0, lang)}° (requested 40°)")]
        if paso == 2:
            res.append(T(f"Lóbulo de rejilla {num(m['nivel_en_rejilla_dB'], 1, lang)} dB sobre la zona brillante",
                         f"Grating lobe {num(m['nivel_en_rejilla_dB'], 1, lang)} dB above the bright zone"))
        elif m["ancho_3dB_horizontal_deg"] is None:
            res.append(T("El lóbulo a −3 dB llega al borde del hemisferio", "The −3 dB lobe reaches the hemisphere edge"))
        else:
            res.append(T(f"Ancho del haz a −3 dB: {num(m['ancho_3dB_horizontal_deg'], 0, lang)}°",
                         f"Beam width at −3 dB: {num(m['ancho_3dB_horizontal_deg'], 0, lang)}°"))
        out.update(titulo=T("Límites físicos", "Physical limits"), sub=subs[paso],
                   ecuacion=r"$d < \frac{\lambda}{1 + |\sin\theta_0|}$", teoria=teo[paso], resultado=res)
    elif cid == "reales":
        m = cap["sin_robustez"]
        ac, rng = _ac(m, lang)
        out.update(titulo=T("Altavoces reales", "Real loudspeakers"),
                   sub=(T("Filtro sin robustez, con 64 unidades idénticas.", "Non-robust filter, with 64 identical units."),
                        T(f"El mismo filtro con unidades reales (σ_Bl = {F['sbl']} %).",
                          f"The same filter with real units (σ_Bl = {F['sbl']} %)."))[paso],
                   ecuacion=r"$U_i = g_i\,q_i,\quad \mathrm{E}[g] = \mu,\quad \mathrm{Var}[g] = s^2$",
                   teoria=[T(f"Cada unidad responde distinto: s = {F['s1k']} a 1 kHz.",
                             f"Each unit responds differently: s = {F['s1k']} at 1 kHz."),
                           T("El filtro sin robustez depende de cancelaciones finas.",
                             "The non-robust filter relies on fine cancellations.")],
                   resultado=([T(f"Contraste con unidades idénticas: {num(m['contraste_nominal_dB'], 1, lang)} dB",
                                 f"Contrast with identical units: {num(m['contraste_nominal_dB'], 1, lang)} dB")]
                              if paso == 0 else
                              [T(f"Contraste con unidades reales: {ac}", f"Contrast with real units: {ac}"), rng]))
    elif cid == "robusto":
        m = cap["robusto_1000"]
        ac, rng = _ac(m, lang)
        out.update(titulo=T("Diseño robusto", "Robust design"),
                   sub=T("El diseño cuenta con la dispersión y recupera el contraste.",
                         "The design accounts for the spread and recovers the contrast."),
                   ecuacion=r"$\left(|\mu|^2 H^{\mathsf{H}}H + s^2\,\mathrm{diag}\,\|h_i\|^2\right) q = \mu^{*} H^{\mathsf{H}} p_t$",
                   teoria=[T("Minimiza el error esperado sobre la dispersión de las unidades.",
                             "It minimises the expected error over the unit spread."),
                           T("El término s² castiga depender de cancelaciones finas.",
                             "The s² term penalises relying on fine cancellations.")],
                   resultado=[T(f"Contraste con unidades reales: {ac}", f"Contrast with real units: {ac}"), rng,
                              T(f"Máximo simulado: φ {num(m['pico']['phi'], 0, lang)}° (pedido 40°)",
                                f"Simulated peak: φ {num(m['pico']['phi'], 0, lang)}° (requested 40°)")])
    elif cid == "direccion":
        out.update(titulo=T("Dirección a voluntad", "Steering at will"),
                   sub=T("Un diseño robusto por cada dirección pedida.", "One robust design per requested direction."),
                   ecuacion=r"$\mathbf{u}_0 = (\varphi,\ e)\ \rightarrow\ q(\mathbf{u}_0)$",
                   teoria=[T("Cada cuadro: un diseño nuevo, sin interpolar filtros.",
                             "Each frame: a new design, no filter interpolation.")])
    return out


def excursion(D, cid: str, paso: int):
    """(caso, excursión p95 en mm) del paso, o None si no aplica."""
    k = {"superposicion": ("en_fase", "retardo_suma"), "reales": ("sin_robustez", "sin_robustez"),
         "robusto": ("robusto_1000",)}.get(cid)
    if cid == "limites":
        k = tuple(f"robusto_{f:g}" for f in D.cfg_cap["frecuencias_Hz"])
    if k is None:
        return None
    caso = k[paso]
    return caso, float(D.cap["casos"][caso]["excursion_p95_mm"])


def cuadro_tray(D, k: int, lang: str) -> dict:
    """Cifras de un cuadro de la trayectoria (solo valores publicados en ``direcciones.npz``)."""
    T = lambda es, en: _t(lang, es, en)  # noqa: E731
    r = D.r
    ac = r["contraste"][k]
    seg = D.cfg["trayectoria"][int(r["segmento"][k])]
    nombres_en = {"Al frente": "Straight ahead", "Barrido horizontal": "Horizontal sweep",
                  "Barrido vertical": "Vertical sweep", "Diagonales": "Diagonals", "Círculo": "Circle"}
    return {"tramo": seg["nombre"] if lang == "es" else nombres_en.get(seg["nombre"], seg["nombre"]),
            "pedida": T("Pedida: ", "Requested: ") + f"φ {num(r['phi'][k], 1, lang)}°  e {num(r['e'][k], 1, lang)}°",
            "maximo": T("Máximo simulado: ", "Simulated peak: ")
            + f"φ {num(r['pico_phi'][k], 0, lang)}°  e {num(r['pico_e'][k], 0, lang)}°",
            "dif": T(f"a {num(r['dif_deg'][k], 1, lang)}° de la pedida", f"{num(r['dif_deg'][k], 1, lang)}° from the request"),
            "contraste": T("Contraste: ", "Contrast: ") + f"{num(np.median(ac), 1, lang)} dB",
            "rango": f"p5–p95: {num(np.percentile(ac, 5), 1, lang)} – {num(np.percentile(ac, 95), 1, lang)} dB"}
