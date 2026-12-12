# Storyboard: dirigir el sonido con una matriz 8 × 8

Generado por `python -m electroacoustic_simulator.animacion.matriz.render --storyboard`. Cifras de `results/matriz_capitulos/` y `results/matriz_8x8/` de AcousticBeamforming.

| Tiempo (s) | Capítulo | «Qué está pasando» | Cifra destacada | Cámara (acimut, elevación) |
|---|---|---|---|---|
| 0,0–6,0 |  Apertura | Círculo publicado (cuadros 780–959) con estela; título a 4,5 s. | — | 134→142°, 10° |
| 6,0–8,0 | 1 El problema | Objetivo: sonido hacia una dirección y silencio en todas las demás. | — | 142→153°, 10→26° |
| 8,0–10,0 | 1 El problema | Ámbar: la dirección pedida y 6 puntos a 4° (zona brillante). | — | 153→155°, 26° |
| 10,0–12,0 | 1 El problema | Gris: el resto del hemisferio, a más de 5°; el contraste compara ambas zonas. | — | 155→158°, 26° |
| 12,0–14,0 | 2 Un altavoz | Un solo PC68-4 a 1 kHz, en una pantalla infinita. | — | 158→153°, 26→22° |
| 14,0–16,0 | 2 Un altavoz | Radia casi igual hacia todo el hemisferio: ka = 0,48 < 0,5. | — | 153→155°, 22° |
| 16,0–18,0 | 2 Un altavoz | A 90° cae solo 0,25 dB: sin matriz no hay haz. | −0,25 dB · a 90° respecto del eje | 155→158°, 22° |
| 18,0–20,5 | 3 Superposición | Las 64 unidades en fase: sus ondas se suman al frente. | — | 158→158°, 22° |
| 20,5–23,0 | 3 Superposición | Haz al frente de 24° a −3 dB; el resto se cancela en parte. | 15,3 dB · contraste hacia 0° | 158→156°, 22° |
| 23,0–25,5 | 3 Superposición | Retardo y suma: cada unidad se retrasa para que todas lleguen juntas a 40°. | — | 156→154°, 22° |
| 25,5–28,0 | 3 Superposición | El haz gira a 40° y se ensancha a 33°. | 13,6 dB · contraste hacia 40° | 154→152°, 22° |
| 28,0–30,0 | 4 Límites físicos | 250 Hz: λ = 1,37 m, casi el doble de la matriz (0,71 m). | — | 152→178°, 22→52° |
| 30,0–31,5 | 4 Límites físicos | Con λ tan grande, el haz es ancho y su máximo se desvía 14°. | 7,0 dB · contraste a 250 Hz | 178→179°, 52° |
| 31,5–33,5 | 4 Límites físicos | 1000 Hz: el haz apunta a 39°, a 1° de lo pedido. | 39° · máximo simulado (pedido 40°) | 179→180°, 52° |
| 33,5–35,0 | 4 Límites físicos | El haz mide 25° a −3 dB y el contraste sube a 15,6 dB. | 15,6 dB · contraste a 1000 Hz | 180→181°, 52° |
| 35,0–36,5 | 4 Límites físicos | 3150 Hz: con 8,9 cm entre unidades, sobre 2,35 kHz hay lóbulos de rejilla. | — | 181→182°, 52° |
| 36,5–38,5 | 4 Límites físicos | El máximo salta a −36°; el contraste de 19,9 dB no lo delata. | −36° · máximo simulado (pedido 40°) | 182→184°, 52° |
| 38,5–41,0 | 5 Unidades reales | Filtro sin robustez con 64 unidades idénticas: funciona. | 19,0 dB · contraste con unidades idénticas | 184→152°, 52→26° |
| 41,0–43,5 | 5 Unidades reales | Ahora cada unidad es distinta: su Bl varía un 30,6 % (desviación típica). | — | 152→154°, 26° |
| 43,5–46,0 | 5 Unidades reales | El filtro dependía de cancelaciones finas: el contraste cae a −0,4 dB. | −0,4 dB · contraste con unidades reales | 154→156°, 26° |
| 46,0–48,5 | 5 Unidades reales | Y pide 16,7 mm de excursión: 8,4 veces el Xmax. | −0,4 dB · contraste con unidades reales | 156→158°, 26° |
| 48,5–50,5 | 6 Diseño robusto | El diseño robusto incluye la dispersión de las unidades al calcular los filtros. | — | 158→158°, 26° |
| 50,5–52,5 | 6 Diseño robusto | Con las mismas unidades reales recupera el contraste. | 15,6 dB · contraste con unidades reales | 158→160°, 26° |
| 52,5–54,5 | 6 Diseño robusto | Excursión de 0,021 mm, muy por debajo del Xmax. | 15,6 dB · contraste con unidades reales | 160→162°, 26° |
| 54,5–55,5 | 7 Dirección a voluntad | Cada cuadro tiene su propio diseño robusto, sin interpolar filtros. | — | 162→177°, 26→24° |
| 55,5–63,0 | 7 Dirección a voluntad | Barrido horizontal: la dirección pedida va de −50° a 50°. | — | 177→180°, 24° |
| 63,0–70,5 | 7 Dirección a voluntad | Barrido vertical: elevación de −40° a 40°. | — | 180→143°, 24→18° |
| 70,5–78,0 | 7 Dirección a voluntad | Diagonales: φ y e cambian a la vez (±40°, ±30°). | — | 143→157°, 18→14° |
| 78,0–83,0 | 7 Dirección a voluntad | Círculo de 35° alrededor del frente; el haz lo sigue. | — | 157→164°, 14° |
| 83,0–86,0 | 7 Dirección a voluntad | En todo el recorrido, el máximo queda a ≤ 4,4° de lo pedido. | — | 164→166°, 14° |
| 86,6–87,6 |  Resumen | Un altavoz a 1 kHz: casi omnidireccional (−0,25 dB a 90°). | — | 168→171°, 15→16° |
| 87,6–88,6 |  Resumen | La matriz forma el haz; hacia 40°, sobre 2,35 kHz aparecen lóbulos de rejilla. | — | 171→171°, 16° |
| 88,6–89,6 |  Resumen | Sin robustez: −0,4 dB con unidades reales; robusto: 15,6 dB. | — | 171→171°, 16° |
| 89,6–90,6 |  Resumen | Recorrido completo: contraste mediano de 14,8 a 16,3 dB. | — | 171→172°, 16° |
| 90,6–92,0 |  Resumen | Máximo a 1,0° de lo pedido (mediana); 4,4° como máximo. | — | 172→172°, 16° |

Escena 3D a escala real: semiplanos de presión instantánea (CET-D9) que contienen el eje del haz, sin dato a menos de 15 cm de cualquier altavoz, y cúpula de nivel a 3 m (CET-L17), vista por dentro. Panel derecho: «Qué está pasando» (frases sincronizadas), filtros (fasores de q, color = velocidad del cono) y resultado (cifra destacada y, en las secciones 5 y 6, la excursión frente a Xmax).

Cámara: acimut desde +y hacia +x. La cúpula muestra solo su mitad lejana (vista por dentro), así que todo el video mira desde detrás de la matriz (acimut > 90°): la dirección pedida y el lóbulo de rejilla caen en esa mitad. Desde detrás, φ > 0 queda a la izquierda; el panel de filtros se dibuja con la misma orientación y lo rotula («vista desde detrás · ← φ +»). En la apertura y el capítulo 7 se muestra, translúcido, el plano que contiene el movimiento del haz en cada tramo y se apaga el que quedaría de canto.

