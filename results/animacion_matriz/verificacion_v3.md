# Verificación de la animación v3 de la matriz 8 × 8

Videos: [`haz_matriz.mp4`](haz_matriz.mp4) (español) y [`haz_matriz_en.mp4`](haz_matriz_en.mp4) (inglés).

| Propiedad | Valor |
|---|---|
| Duración | 92,0 s, 2760 cuadros |
| Imagen | 1920 × 1080, 30 fps, H.264 yuv420p, sin audio. Misma resolución y frecuencia que la v2. |
| Procedencia (metadatos `comment` de los dos MP4 y `textos{,_en}.json`) | Master de AcousticBeamforming, `43ec4e670defe9857b17dcd47a97250bd0fe58b3`, con el árbol limpio. Render hecho con `6487ee65168ae1b6df2be1b3af014ff08855153f`, de árbol idéntico. |
| Banco | SHA-256 `9a07f2c6…ae941cde7` |
| Código del render | ElectroacousticSimulator `552f824` (los segmentos 0 y 3) y `0542197` (los segmentos 1 y 2). Entre los dos solo cambia el número de procesos por defecto del render, no el dibujo. |

**Estado de master.** Los dos PR están fusionados. AcousticBeamforming master es `43ec4e6` (PR #10) y
AcousticSourceModeling master es `f8c55e1` (PR #6). Ambas fusiones dejan el árbol idéntico a la cabeza de su rama
(`git diff` vacío contra `6487ee6` y `6624328`), así que el video, renderizado con `6487ee6`, muestra las cifras de
master. Al pasar a master se regeneraron los manifiestos: solo cambia el commit registrado. Los metadatos de los MP4
se reescribieron sin recodificar: el MD5 de la pista de video es el mismo antes y después.

## 1. Trazabilidad de cada cifra en pantalla

Fuente: `results/matriz_capitulos/resumen.json` (casos) y `results/matriz_8x8/` (trayectoria) de
AcousticBeamforming. «Recalculado» quiere decir que el test lo obtiene por otro camino, sin pasar por el resumen.
Todas las comprobaciones están en `tests/test_animacion_matriz.py`, para los dos idiomas.

| Sección | Cifra en pantalla | Valor publicado | Comprobación independiente |
|---|---|---|---|
| 1 | Zona brillante: la dirección pedida y 6 puntos a 4° | configuración | — |
| 1 | Zona oscura: hemisferio sin las direcciones a menos de 5° | configuración | Texto corregido: ya no dice «800 direcciones a más de 5°» |
| 2 | ka = 0,48 < 0,5 | 0,4755 | ka = 2π·1000/343,23·0,02598 = 0,4755 ✔. Criterio ka < 0,5 de Beranek y Mellow. |
| 2 | −0,25 dB a 90° | −0,2467 dB | 20·log10(2J1(ka)/ka) = −0,2467 dB ✔ (B&M ec. 13.102) |
| 2 | Contraste hacia 40°: 0,1 dB | 0,064 dB | — |
| 3 | En fase: 15,3 dB (p5–p95: 15,1 – 15,5); ancho 24° | 15,32; 24° | 0,886·λ/(N·d) = 24,5° ✔ (rejilla de 1°) |
| 3 | Retardo y suma: 13,6 dB (13,4 – 13,8); ancho 33° | 13,61; 33° | 24,5°/cos 40° = 31,9° ✔ (ensanchamiento al girar; rejilla de 1°) |
| 4 | 250 Hz: λ = 1,37 m; matriz de 0,71 m | c/f; N·d | ✔ |
| 4 | 250 Hz: máximo desviado 14°; 7,0 dB | 14,3°; 7,03 dB | ✔ |
| 4 | 1 kHz: máximo a 39° (1° de lo pedido); 25° a −3 dB; 15,6 dB (15,3 – 15,9) | 39°; 25°; 15,63 | ✔ |
| 4 | Lóbulos de rejilla sobre 2,35 kHz (hacia 40°) | 2347,6 Hz | c/(d(1 + sin 40°)) = 2347,6 Hz ✔ (B&M §13.16) |
| 4 | 3150 Hz: máximo a −36°; lóbulo predicho a −35,6°; 1,8 dB sobre la zona brillante; contraste 19,9 dB | −36°; −35,56°; 1,85; 19,87 | arcsin(sin 40° − λ/d) = −35,56° ✔; máximo a menos de 2° del predicho ✔ |
| 5 | Unidades idénticas: 19,0 dB | 19,04 | ✔ |
| 5 | Desviación de Bl: 30,6 % | metadatos del banco | ✔ |
| 5 | Unidades reales: −0,4 dB (p5–p95 en 80 arreglos: −9,5 – 2,8) | −0,42 | ✔ |
| 5 | Excursión: 16,74 mm, 8,4 veces el Xmax | 16,742 mm; Xmax 2 mm | 16,742/2 = 8,37 ✔. Xmax del PC68-4: 2,0 mm (hoja de datos de Dayton Audio). |
| 6 | Robusto: 15,6 dB (15,3 – 15,9); máximo a φ 39°; 0,021 mm, 1 % del Xmax | 15,63; 39°; 0,0213 mm | ✔ |
| 7 | Contraste, dirección pedida, máximo y desviación, cuadro a cuadro | `direcciones.npz` | Mediana y p5–p95 recalculados en cada cuadro ✔ |
| 7 | Peor desviación del máximo: 4,4° | 4,36° | Máximo de `dif_deg` ✔ |
| Resumen | Contraste mediano de 14,8 a 16,3 dB; máximo a 1,0° (mediana) y 4,4° | `resumen.json` | Recalculados desde `direcciones.npz` ✔ |

## 2. Comprobaciones físicas de la escena

| Comprobación | Resultado |
|---|---|
| Planos y cúpula frente a `baffled_piston` con las ganancias del banco, en 11 instantes (apertura y cambio a medias incluidos) | Planos: error ≤ 1e−9 ✔. Cúpula: ≤ 1e−6 dB ✔. |
| Máscara de los planos | Válido si y solo si está a ≥ 15 cm de todos los altavoces ✔. Opacidad 0 fuera y 1 desde 17 cm ✔. |
| Precisión del campo lejano en el borde de la máscara (15 cm), frente a la integral de Rayleigh, hasta 3150 Hz | ≤ 0,07 dB y ≤ 3,7° |
| Rayos claros en los planos a 3150 Hz | Nulos reales entre lóbulos: el patrón es el mismo con 241 y con 481 radios |
| Plano y cúpula leídos de los píxeles del fotograma publicado de la sección 3 | Coinciden con el modelo ✔ |
| Dirección pedida (y a 3150 Hz el lóbulo) en la mitad visible de la cúpula, en los 2760 cuadros | d·u < −0,2 ✔ |
| Apertura | Cuadros consecutivos del círculo publicado ✔. La estela son las direcciones pedidas publicadas ✔. |
| Sección 5 | De 0 a 64 unidades reales en 2,5 s, sin retroceder ✔ |

## 3. Ritmo (tiempos muertos)

Criterio: media de |f(t) − f(t − 1 s)| en luminancia a 480 × 270 menor que 1,5 durante más de 1,5 s. Es el mismo
criterio que la medición de la v2.

| Medida | v2 | v3 |
|---|---|---|
| Tiempo sin cambio de imagen | 94,6 de 138 s (14 tramos; el más largo, 13,3 s) | 39,9 de 92 s (15 tramos; el más largo, 5,4 s) |
| Tramo más largo sin cambio de imagen ni de frase | — | 2,5 s (16 tramos de 1,6 a 2,5 s) |

El tramo de 5,4 s es la sección 1: la escena no cambia, pero entran frases nuevas a los 2 y a los 4 s. El video en
inglés da lo mismo (39,7 s; 2,5 s).

### Duraciones

| Sección | Duración |
|---|---|
| Apertura | 6 s |
| 1. El problema | 6 s |
| 2. Un altavoz | 6 s |
| 3. Superposición | 10 s |
| 4. Límites | 10,5 s |
| 5. Unidades reales | 10 s |
| 6. Robusto | 6 s |
| 7. Dirección | 31,5 s |
| Resumen | 6 s |
| **Total** | **92 s** |

## 4. Tests

- `python -m pytest tests/` da 88 tests aprobados, entre ellos los 45 de `tests/test_animacion_matriz.py`.
- AcousticBeamforming master `43ec4e6`: 86 tests aprobados en local; CI de master verde.
- AcousticSourceModeling master `f8c55e1`: 108 tests aprobados en local, entre ellos el que regenera el banco de 64
  unidades y lo compara con el de AcousticBeamforming; CI de master verde (3/3).

## 5. Supuestos y límites (en pantalla y en `docs/animacion_matriz.md`)

- Es una simulación, no una medición.
- Pistones en pantalla infinita, campo lejano de cada pistón, sin sala ni difracción de borde.
- Sin acoplamiento mutuo: se comprobó despreciable para el arreglo lineal de 16 unidades, no para esta matriz.
- Las desviaciones de Re, Mms, Cms y Rms vienen de la tesis y siguen sin verificar (bloqueo B2). La de Bl (30,6 %)
  es una decisión documentada.
