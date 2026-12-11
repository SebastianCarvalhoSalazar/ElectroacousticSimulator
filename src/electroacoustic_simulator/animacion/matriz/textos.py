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
                    T("Sin dato a menos de 15 cm de cualquier altavoz.", "No data closer than 15 cm to any loudspeaker.")],
        "tarjetas": [T("Teoría", "Theory"), T("Filtros", "Filters"), T("Resultado", "Result"),
                     T("Flecha: amplitud y fase del filtro. Color: velocidad del cono.",
                       "Arrow: filter amplitude and phase. Colour: cone velocity."),
                     T("vista de frente  ·  φ + →", "front view  ·  φ + →"),
                     T("vista desde detrás  ·  ← φ +", "rear view  ·  ← φ +"),
                     T("Qué está pasando", "What is happening")],
        "excursion": [T(f"Excursión p95 para 1 Pa a {R} m", f"p95 excursion for 1 Pa at {R} m"),
                      f"Xmax {_g(D.xmax_mm, lang)} mm"],
        "cierre": [T("Resumen", "Summary"),
                   T(f"Un altavoz a 1 kHz: casi omnidireccional ({num(cap['piston']['nivel_rel_eje_dB']['90'], 2, lang)} dB a 90°).",
                     f"One driver at 1 kHz: almost omnidirectional ({num(cap['piston']['nivel_rel_eje_dB']['90'], 2, lang)} dB at 90°)."),
                   T(f"La matriz forma el haz; hacia 40°, sobre {num(rj['f_max_sin_rejilla_Hz'] / 1000, 2, lang)} kHz aparecen lóbulos de rejilla.",
                     f"The matrix forms the beam; towards 40°, above {num(rj['f_max_sin_rejilla_Hz'] / 1000, 2, lang)} kHz grating lobes appear."),
                   T(f"Sin robustez: {num(cap['sin_robustez']['contraste_dB']['p50'], 1, lang)} dB con unidades reales; robusto: {num(cap['robusto_1000']['contraste_dB']['p50'], 1, lang)} dB.",
                     f"Non-robust: {num(cap['sin_robustez']['contraste_dB']['p50'], 1, lang)} dB with real units; robust: {num(cap['robusto_1000']['contraste_dB']['p50'], 1, lang)} dB."),
                   T(f"Recorrido completo: contraste mediano de {num(p50['min'], 1, lang)} a {num(p50['max'], 1, lang)} dB.",
                     f"Full path: median contrast from {num(p50['min'], 1, lang)} to {num(p50['max'], 1, lang)} dB."),
                   T(f"Máximo a {num(dd['mediana'], 1, lang)}° de lo pedido (mediana); {num(dd['max'], 1, lang)}° como máximo.",
                     f"Peak {num(dd['mediana'], 1, lang)}° from the request (median); {num(dd['max'], 1, lang)}° at most.")],
        "zonas": [T(f"Brillante: la dirección pedida y {b['n_anillo']} puntos a {_g(b['radio_anillo_deg'], lang)}°.",
                    f"Bright: the requested direction and {b['n_anillo']} points at {_g(b['radio_anillo_deg'], lang)}°."),
                  T(f"Oscura: hemisferio de {o['n_puntos_hemisferio']} direcciones, sin las de menos de {_g(o['exclusion_deg'], lang)}°.",
                    f"Dark: hemisphere of {o['n_puntos_hemisferio']} directions, minus those within {_g(o['exclusion_deg'], lang)}°."),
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
                           T(f"ka = {num(m['ka'], 2, lang)} < 0,5: casi una fuente puntual.".replace("0,5", num(0.5, 1, lang)),
                             f"ka = {num(m['ka'], 2, lang)} < 0.5: almost a point source.")],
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
        out.update(titulo=T("Unidades reales", "Real units"),
                   sub=(T("Filtro sin robustez: primero, 64 unidades idénticas.",
                          "Non-robust filter: first, 64 identical units."),
                        T(f"El mismo filtro, ahora con unidades reales (desviación de Bl: {F['sbl']} %).",
                          f"The same filter, now with real units (Bl deviation: {F['sbl']} %)."))[paso],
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


# ----------------------------------------------------------------------------------------------- «Qué está pasando»
K_DIRECCION_S = 1.5  # = guion.K_DIRECCION / fps (el test lo comprueba)
MANTENER = "="  # el evento conserva la cifra destacada anterior; None la retira (cambió el estado dibujado)


def _hero(valor, etiqueta, lineas=()):
    return {"valor": valor, "etiqueta": etiqueta, "lineas": list(lineas)}


def eventos(D, lang: str, cid: str) -> list[dict]:
    """Eventos de un capítulo: {t: s desde su inicio, frase: «Qué está pasando», hero: cifra destacada o None,
    excursion: True si desde ahí se muestra la barra de excursión}. Toda cifra sale de lo publicado."""
    T = lambda es, en: _t(lang, es, en)  # noqa: E731
    cap, cfg = D.cap["casos"], D.cfg
    rj = cap["rejilla"]
    n = lambda x, nd=1: num(x, nd, lang)  # noqa: E731
    ev = []

    def e(t, frase, hero=MANTENER, excursion=False):
        ev.append({"t": float(t), "frase": frase, "hero": hero, "excursion": excursion})

    if cid == "problema":
        b, o = cfg["brillante"], cfg["oscura"]
        e(0, T("Objetivo: sonido hacia una dirección y silencio en todas las demás.",
               "Goal: sound towards one direction and silence everywhere else."))
        e(2, T(f"Ámbar: la dirección pedida y {b['n_anillo']} puntos a {_g(b['radio_anillo_deg'], lang)}° (zona brillante).",
               f"Amber: the request and {b['n_anillo']} points at {_g(b['radio_anillo_deg'], lang)}° (bright zone)."))
        e(4, T(f"Gris: el resto del hemisferio, a más de {_g(o['exclusion_deg'], lang)}°; el contraste compara ambas zonas.",
               f"Grey: the rest of the hemisphere, beyond {_g(o['exclusion_deg'], lang)}°; contrast compares both zones."))
    elif cid == "piston":
        m = cap["piston"]
        e(0, T(f"Un solo PC68-4 a {_g(m['f_Hz'] / 1000, lang)} kHz, en una pantalla infinita.",
               f"A single PC68-4 at {_g(m['f_Hz'] / 1000, lang)} kHz, in an infinite baffle."))
        e(2, T(f"Radia casi igual hacia todo el hemisferio: ka = {n(m['ka'], 2)} < {n(0.5)}.",
               f"It radiates almost equally over the hemisphere: ka = {n(m['ka'], 2)} < {n(0.5)}."))
        e(4, T(f"A 90° cae solo {n(-m['nivel_rel_eje_dB']['90'], 2)} dB: sin matriz no hay haz.",
               f"At 90° it drops only {n(-m['nivel_rel_eje_dB']['90'], 2)} dB: no matrix, no beam."),
          _hero(f"{n(m['nivel_rel_eje_dB']['90'], 2)} dB", T("a 90° respecto del eje", "at 90° re on-axis"),
                [T(f"Contraste hacia 40°: {n(m['contraste_dB'])} dB", f"Contrast towards 40°: {n(m['contraste_dB'])} dB")]))
    elif cid == "superposicion":
        a, r = cap["en_fase"], cap["retardo_suma"]
        e(0, T("Las 64 unidades en fase: sus ondas se suman al frente.",
               "All 64 units in phase: their waves add up straight ahead."), None)
        e(2.5, T(f"Haz al frente de {n(a['ancho_3dB_horizontal_deg'], 0)}° a −3 dB; el resto se cancela en parte.",
                 f"A {n(a['ancho_3dB_horizontal_deg'], 0)}° beam ahead at −3 dB; the rest partly cancels."),
          _hero(f"{n(a['contraste_dB']['p50'])} dB", T("contraste hacia 0°", "contrast towards 0°"),
                [f"p5–p95: {n(a['contraste_dB']['p5'])} – {n(a['contraste_dB']['p95'])} dB",
                 T(f"Ancho a −3 dB: {n(a['ancho_3dB_horizontal_deg'], 0)}°", f"Width at −3 dB: {n(a['ancho_3dB_horizontal_deg'], 0)}°")]))
        e(5, T("Retardo y suma: cada unidad se retrasa para que todas lleguen juntas a 40°.",
               "Delay and sum: each unit is delayed so all arrive together at 40°."), None)
        e(7.5, T(f"El haz gira a 40° y se ensancha a {n(r['ancho_3dB_horizontal_deg'], 0)}°.",
                 f"The beam turns to 40° and widens to {n(r['ancho_3dB_horizontal_deg'], 0)}°."),
          _hero(f"{n(r['contraste_dB']['p50'])} dB", T("contraste hacia 40°", "contrast towards 40°"),
                [f"p5–p95: {n(r['contraste_dB']['p5'])} – {n(r['contraste_dB']['p95'])} dB",
                 T(f"Ancho a −3 dB: {n(r['ancho_3dB_horizontal_deg'], 0)}°", f"Width at −3 dB: {n(r['ancho_3dB_horizontal_deg'], 0)}°")]))
    elif cid == "limites":
        f0, f1, f2 = D.cfg_cap["frecuencias_Hz"]
        m0, m1, m2 = (cap[f"robusto_{f:g}"] for f in (f0, f1, f2))
        ap = cfg["matriz"]["nx"] * cfg["matriz"]["separacion_m"]
        d_cm = cfg["matriz"]["separacion_m"] * 100
        pr = rj["phi_rejilla_deg"][f"{f2:g}"]
        e(0, T(f"{_g(f0, lang)} Hz: λ = {n(D.fis.c / f0, 2)} m, casi el doble de la matriz ({n(ap, 2)} m).",
               f"{_g(f0, lang)} Hz: λ = {n(D.fis.c / f0, 2)} m, almost twice the matrix ({n(ap, 2)} m)."), None)
        e(2, T(f"Con λ tan grande, el haz es ancho y su máximo se desvía {n(m0['pico']['dif_deg'], 0)}°.",
               f"With such a long λ, the beam is wide and its peak strays {n(m0['pico']['dif_deg'], 0)}°."),
          _hero(f"{n(m0['contraste_dB']['p50'])} dB", T(f"contraste a {_g(f0, lang)} Hz", f"contrast at {_g(f0, lang)} Hz"),
                [T(f"Máximo simulado: φ {n(m0['pico']['phi'], 0)}° (pedido 40°)", f"Simulated peak: φ {n(m0['pico']['phi'], 0)}° (requested 40°)")]))
        e(3.5, T(f"{_g(f1, lang)} Hz: el haz apunta a {n(m1['pico']['phi'], 0)}°, a {n(m1['pico']['dif_deg'], 0)}° de lo pedido.",
                 f"{_g(f1, lang)} Hz: the beam points to {n(m1['pico']['phi'], 0)}°, {n(m1['pico']['dif_deg'], 0)}° from the request."),
          _hero(f"{n(m1['contraste_dB']['p50'])} dB", T(f"contraste a {_g(f1, lang)} Hz", f"contrast at {_g(f1, lang)} Hz"),
                [f"p5–p95: {n(m1['contraste_dB']['p5'])} – {n(m1['contraste_dB']['p95'])} dB",
                 T(f"Ancho a −3 dB: {n(m1['ancho_3dB_horizontal_deg'], 0)}°", f"Width at −3 dB: {n(m1['ancho_3dB_horizontal_deg'], 0)}°")]))
        e(7, T(f"{_g(f2, lang)} Hz: con {n(d_cm)} cm entre unidades, sobre {n(rj['f_max_sin_rejilla_Hz'] / 1000, 2)} kHz hay lóbulos de rejilla.",
               f"{_g(f2, lang)} Hz: with {n(d_cm)} cm spacing, above {n(rj['f_max_sin_rejilla_Hz'] / 1000, 2)} kHz grating lobes appear."), None)
        e(8.5, T(f"El máximo salta a {n(m2['pico']['phi'], 0)}°; el contraste de {n(m2['contraste_dB']['p50'])} dB no lo delata.",
                 f"The peak jumps to {n(m2['pico']['phi'], 0)}°; the {n(m2['contraste_dB']['p50'])} dB contrast hides it."),
          _hero(f"{n(m2['pico']['phi'], 0)}°", T("máximo simulado (pedido 40°)", "simulated peak (requested 40°)"),
                [T(f"Lóbulo de rejilla predicho: {n(pr)}°", f"Predicted grating lobe: {n(pr)}°"),
                 T(f"{n(m2['nivel_en_rejilla_dB'])} dB sobre la zona brillante", f"{n(m2['nivel_en_rejilla_dB'])} dB above the bright zone")]))
    elif cid == "reales":
        m = cap["sin_robustez"]
        k = m["excursion_p95_mm"] / m["xmax_mm"]
        e(0, T("Filtro sin robustez con 64 unidades idénticas: funciona.",
               "Non-robust filter with 64 identical units: it works."),
          _hero(f"{n(m['contraste_nominal_dB'])} dB", T("contraste con unidades idénticas", "contrast with identical units")))
        e(2.5, T(f"Ahora cada unidad es distinta: su Bl varía un {num(100 * D.sigma_rel['bl'], 1, lang)} % (desviación típica).",
                 f"Now every unit differs: its Bl varies by {num(100 * D.sigma_rel['bl'], 1, lang)} % (standard deviation)."), None)
        e(5, T(f"El filtro dependía de cancelaciones finas: el contraste cae a {n(m['contraste_dB']['p50'])} dB.",
               f"The filter relied on fine cancellations: contrast drops to {n(m['contraste_dB']['p50'])} dB."),
          _hero(f"{n(m['contraste_dB']['p50'])} dB", T("contraste con unidades reales", "contrast with real units"),
                [T(f"p5–p95 en {D.n_eval} arreglos simulados: {n(m['contraste_dB']['p5'])} – {n(m['contraste_dB']['p95'])} dB",
                   f"p5–p95 over {D.n_eval} simulated arrays: {n(m['contraste_dB']['p5'])} – {n(m['contraste_dB']['p95'])} dB")]))
        e(7.5, T(f"Y pide {n(m['excursion_p95_mm'])} mm de excursión: {n(k)} veces el Xmax.",
                 f"And it needs {n(m['excursion_p95_mm'])} mm of excursion: {n(k)} times Xmax."), excursion=True)
    elif cid == "robusto":
        m = cap["robusto_1000"]
        e(0, T("El diseño robusto incluye la dispersión de las unidades al calcular los filtros.",
               "The robust design includes the unit spread when computing the filters."))
        e(2, T("Con las mismas unidades reales recupera el contraste.", "With the same real units it recovers the contrast."),
          _hero(f"{n(m['contraste_dB']['p50'])} dB", T("contraste con unidades reales", "contrast with real units"),
                [f"p5–p95: {n(m['contraste_dB']['p5'])} – {n(m['contraste_dB']['p95'])} dB",
                 T(f"Máximo simulado: φ {n(m['pico']['phi'], 0)}° (pedido 40°)", f"Simulated peak: φ {n(m['pico']['phi'], 0)}° (requested 40°)")]))
        e(4, T(f"Excursión de {num(m['excursion_p95_mm'], 3, lang)} mm, muy por debajo del Xmax.",
               f"Excursion of {num(m['excursion_p95_mm'], 3, lang)} mm, far below Xmax."), excursion=True)
    elif cid == "direccion":
        nombres = {"barrido_phi": lambda s_: T(f"Barrido horizontal: la dirección pedida va de −{_g(s_['amplitud'], lang)}° a {_g(s_['amplitud'], lang)}°.",
                                               f"Horizontal sweep: the request goes from −{_g(s_['amplitud'], lang)}° to {_g(s_['amplitud'], lang)}°."),
                   "barrido_e": lambda s_: T(f"Barrido vertical: elevación de −{_g(s_['amplitud'], lang)}° a {_g(s_['amplitud'], lang)}°.",
                                             f"Vertical sweep: elevation from −{_g(s_['amplitud'], lang)}° to {_g(s_['amplitud'], lang)}°."),
                   "diagonales": lambda s_: T(f"Diagonales: φ y e cambian a la vez (±{_g(s_['amplitud_phi'], lang)}°, ±{_g(s_['amplitud_e'], lang)}°).",
                                              f"Diagonals: φ and e change together (±{_g(s_['amplitud_phi'], lang)}°, ±{_g(s_['amplitud_e'], lang)}°)."),
                   "circulo": lambda s_: T(f"Círculo de {_g(s_['radio'], lang)}° alrededor del frente; el haz lo sigue.",
                                           f"A {_g(s_['radio'], lang)}° circle around the front; the beam follows it.")}
        e(0, T("Cada cuadro tiene su propio diseño robusto, sin interpolar filtros.",
               "Every frame has its own robust design, with no filter interpolation."))
        t = 0.0
        for seg in cfg["trayectoria"]:
            if seg["tipo"] in nombres and t - K_DIRECCION_S > 0:
                e(t - K_DIRECCION_S, nombres[seg["tipo"]](seg))
            t += float(seg["duracion_s"])
        dd = D.resumen["dif_deg"]
        e(t - K_DIRECCION_S - 6.0, T(f"En todo el recorrido, el máximo queda a ≤ {n(dd['max'])}° de lo pedido.",
                                     f"Along the whole path, the peak stays within {n(dd['max'])}° of the request."))
    return ev


def evento_actual(evs, t_cap):
    """Índice del último evento con t ≤ t_cap (−1 si ninguno)."""
    i = -1
    for j, ev in enumerate(evs):
        if ev["t"] <= t_cap + 1e-9:
            i = j
    return i


def panel(evs, t_cap):
    """Estado del panel en t_cap: (frases visibles [(texto, actual, s desde que apareció)], cifra, excursión)."""
    i = evento_actual(evs, t_cap)
    frases = [(evs[j]["frase"], j == i, t_cap - evs[j]["t"]) for j in range(max(0, i - 2), i + 1)]
    hero, exc = None, False
    for ev in evs[: i + 1]:
        if ev["hero"] != MANTENER:
            hero = ev["hero"]
        exc = exc or ev["excursion"]
    return frases, hero, exc


def hero_tray(D, k: int, lang: str):
    """Cifra destacada de un cuadro de la trayectoria (capítulo 7)."""
    T = lambda es, en: _t(lang, es, en)  # noqa: E731
    c = cuadro_tray(D, k, lang)
    ac = D.r["contraste"][k]
    return _hero(f"{num(np.median(ac), 1, lang)} dB", T("contraste en este cuadro", "contrast in this frame"),
                 [c["pedida"], c["maximo"] + "  ·  " + c["dif"]])


def excursion_txt(D, caso: str, lang: str):
    """(rótulo, cifra, comparación con Xmax, supera) de la excursión p95 de un caso publicado."""
    T = lambda es, en: _t(lang, es, en)  # noqa: E731
    m = D.cap["casos"][caso]
    x, xm = float(m["excursion_p95_mm"]), float(m["xmax_mm"])
    cifra = f"{num(x, 3 if x < 0.1 else 2, lang)} mm"
    if x > xm:
        comp = T(f"{num(x / xm, 1, lang)} veces el Xmax", f"{num(x / xm, 1, lang)} times Xmax")
    else:
        comp = T(f"{num(100 * x / xm, 0, lang)} % del Xmax", f"{num(100 * x / xm, 0, lang)} % of Xmax")
    R = _g(D.R, lang)
    return T(f"Excursión p95 para 1 Pa a {R} m", f"p95 excursion for 1 Pa at {R} m"), cifra, comp, x > xm
