# Storyboard: dirigir el sonido con una matriz 8 × 8

Generado por `python -m electroacoustic_simulator.animacion.matriz.render --storyboard`. Cifras de `results/matriz_capitulos/` y `results/matriz_8x8/` de AcousticBeamforming.

| Tiempo (s) | Capítulo | Paso | Ecuación | Resultado | Cámara (acimut, elevación) |
|---|---|---|---|---|---|
| 0,0–6,0 |  Gancho | — | — | — | 160→176°, 22° |
| 6,0–20,0 | 1 El problema | Sonido hacia una dirección, silencio en el resto. | $AC = 10\,\log_{10}\,\frac{\langle |p_b|^2 \rangle}{\langle |p_d|^2 \rangle}$ | Brillante: 7 puntos a 4° de la dirección pedida.; Oscura: 800 direcciones a más de 5°.; Evaluación: 80 arreglos simulados, 6000 direcciones.; Brillante ≤ 5°, oscura ≥ 10° de la pedida. | 176→160°, 22→26° |
| 20,0–32,0 | 2 Un altavoz | A 1 kHz radia casi igual en todas direcciones. | $p = \frac{j\omega\rho U\, e^{-jkr}}{2\pi r}\;\frac{2J_1(ka\,\sin\theta)}{ka\,\sin\theta}$ | Nivel a 90°: −0,25 dB respecto del eje; Contraste hacia 40°: 0,1 dB | 160→160°, 26→22° |
| 32,0–40,0 | 3 Superposición | En fase: las 64 ondas se suman al frente. | $p(\mathbf{x}) = \sum_i H_i(\mathbf{x})\,U_i$ | Contraste hacia 0°: 15,3 dB; p5–p95: 15,1 – 15,5 dB; Ancho del haz a −3 dB: 24° | 160→156°, 22° |
| 40,0–48,0 | 3 Superposición | Retardo y suma: un gradiente de fase inclina el haz. | $w_i = e^{-jk\,\mathbf{u}_0\cdot\mathbf{x}_i}$ | Contraste hacia 40°: 13,6 dB; p5–p95: 13,4 – 13,8 dB; Ancho del haz a −3 dB: 33° | 156→152°, 22° |
| 48,0–54,0 | 4 Límites físicos | 250 Hz: la matriz es pequeña frente a la longitud de onda. | $d < \frac{\lambda}{1 + |\sin\theta_0|}$ | Contraste: 7,0 dB; p5–p95: 6,2 – 7,4 dB; Máximo simulado: φ 54° (pedido 40°); El lóbulo a −3 dB llega al borde del hemisferio | 152→179°, 22→52° |
| 54,0–60,0 | 4 Límites físicos | 1000 Hz: el haz apunta donde se pide. | $d < \frac{\lambda}{1 + |\sin\theta_0|}$ | Contraste: 15,6 dB; p5–p95: 15,3 – 15,9 dB; Máximo simulado: φ 39° (pedido 40°); Ancho del haz a −3 dB: 25° | 179→181°, 52° |
| 60,0–66,0 | 4 Límites físicos | 3150 Hz: aparece un lóbulo de rejilla. | $d < \frac{\lambda}{1 + |\sin\theta_0|}$ | Contraste: 19,9 dB; p5–p95: 19,5 – 20,1 dB; Máximo simulado: φ −36° (pedido 40°); Lóbulo de rejilla 1,8 dB sobre la zona brillante | 181→184°, 52° |
| 66,0–72,0 | 5 Altavoces reales | Filtro sin robustez, con 64 unidades idénticas. | $U_i = g_i\,q_i,\quad \mathrm{E}[g] = \mu,\quad \mathrm{Var}[g] = s^2$ | Contraste con unidades idénticas: 19,0 dB | 184→153°, 52→26° |
| 72,0–82,0 | 5 Altavoces reales | El mismo filtro con unidades reales (σ_Bl = 30,6 %). | $U_i = g_i\,q_i,\quad \mathrm{E}[g] = \mu,\quad \mathrm{Var}[g] = s^2$ | Contraste con unidades reales: −0,4 dB; p5–p95: −9,5 – 2,8 dB | 153→158°, 26° |
| 82,0–94,0 | 6 Diseño robusto | El diseño cuenta con la dispersión y recupera el contraste. | $\left(|\mu|^2 H^{\mathsf{H}}H + s^2\,\mathrm{diag}\,\|h_i\|^2\right) q = \mu^{*} H^{\mathsf{H}} p_t$ | Contraste con unidades reales: 15,6 dB; p5–p95: 15,3 – 15,9 dB; Máximo simulado: φ 39° (pedido 40°) | 158→162°, 26° |
| 94,0–130,0 | 7 Dirección a voluntad | Un diseño robusto por cada dirección pedida. | $\mathbf{u}_0 = (\varphi,\ e)\ \rightarrow\ q(\mathbf{u}_0)$ | — | 162→170°, 26→16° |
| 130,0–138,0 |  Resumen | — | — | — | 170→172°, 16° |

Escena 3D a escala real: semiplanos de presión instantánea (CET-D9) que contienen el eje del haz y cúpula de nivel a 3 m (CET-L17), vista por dentro. Panel derecho: teoría, filtros (fasores de q, color = velocidad del cono) y resultado con la excursión frente a Xmax.

Cámara: acimut desde +y hacia +x. La cúpula muestra solo su mitad lejana (vista por dentro), así que todo el video mira desde detrás de la matriz (acimut > 90°): la dirección pedida y el lóbulo de rejilla caen en esa mitad. Desde detrás, φ > 0 queda a la izquierda; el panel de filtros se dibuja con la misma orientación y lo rotula («vista desde detrás · ← φ +»). En el capítulo 7 se muestra el plano que contiene el movimiento del haz en cada tramo y se apaga el que quedaría de canto.

