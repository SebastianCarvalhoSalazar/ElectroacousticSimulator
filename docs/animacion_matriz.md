# Animación 3D (v3): dirigir el sonido con una matriz 8 × 8, de punta a punta

Video de 92 s, 1920 × 1080, 30 fps, sin audio, en español
([`haz_matriz.mp4`](../results/animacion_matriz/haz_matriz.mp4)) y en inglés
([`haz_matriz_en.mp4`](../results/animacion_matriz/haz_matriz_en.mp4)), con las mismas cifras. La v2 (138 s, con
ecuaciones en el panel) y la v1 (44 s, globo de directividad) quedan en el historial de git. Explica el problema
completo en nueve partes:

| Parte | Duración | Qué se ve | Caso publicado |
|---|---|---|---|
| Apertura | 6 s | El haz sigue un círculo de 35° (φ y e a la vez), con estela; título a 4,5 s | trayectoria, `results/matriz_8x8/` (cuadros 780–959) |
| 1. El problema | 6 s | Zona brillante y oscura | configuración |
| 2. Un altavoz | 6 s | Pistón a 1 kHz, ka = 0,48 < 0,5: casi omnidireccional (−0,25 dB a 90°) | `piston` |
| 3. Superposición | 10 s | En fase (haz al frente, 15,3 dB) y retardo y suma (haz a 40°, 13,6 dB) | `en_fase`, `retardo_suma` |
| 4. Límites físicos | 10,5 s | 250 Hz (haz ancho), 1 kHz (15,6 dB), 3150 Hz (lóbulo de rejilla a −36°) | `robusto_250/1000/3150`, `rejilla` |
| 5. Unidades reales | 10 s | Filtro sin robustez: 64 unidades idénticas (19,0 dB) que pasan, una a una, a reales (−0,4 dB; 16,74 mm frente a Xmax 2 mm) | `sin_robustez` |
| 6. Diseño robusto | 6 s | PM robusto con las mismas unidades reales (15,6 dB; 0,021 mm) | `robusto_1000` |
| 7. Dirección a voluntad | 31,5 s | Barridos, diagonales y círculo; un diseño por cuadro, con estela | trayectoria (cuadros 45–989) |
| Resumen | 6 s | Una cifra por segundo | `resumen.json` de ambos experimentos |

Código: `src/electroacoustic_simulator/animacion/matriz/`:

- `datos.py`: lee los resultados, comprueba su procedencia y calcula los campos;
- `guion.py`: capítulos, pasos, estados, estela y cámara;
- `textos.py`: rótulos, frases de «Qué está pasando», cifras destacadas y excursión, en español e inglés;
- `escena3d.py`: escena PyVista;
- `render.py`: lienzo, manifiestos y video.

Plan por capítulo, con cada frase y su instante: [`results/animacion_matriz/storyboard.md`](../results/animacion_matriz/storyboard.md).
Verificación (trazabilidad de cada cifra, comprobaciones físicas y ritmo): [`results/animacion_matriz/verificacion_v3.md`](../results/animacion_matriz/verificacion_v3.md).

## Procedencia

Las cifras y los filtros salen de master de AcousticBeamforming, commit
`43ec4e670defe9857b17dcd47a97250bd0fe58b3` (fusión del PR #10), con el árbol limpio en `results/`, `examples/`,
`data/` y `src/`. El video se renderizó con `6487ee65168ae1b6df2be1b3af014ff08855153f`, la cabeza de ese PR: su
árbol es idéntico al de master (`git diff 6487ee6 43ec4e6` vacío), así que las cifras y los campos son los mismos.
El banco de fuentes, `data/source_banks/pc68_sigma_bl_306_n64.npz` de AcousticBeamforming, tiene SHA-256
`9a07f2c6a314f7913b0b9245b62acde318697ac5a6fb15326a5c485ae941cde7`. Lo genera AcousticSourceModeling: en su
master (`f8c55e17349091a39b1cb4f667ab1ac790800c4a`, fusión del PR #6), `test_matriz_bank_reproduces_published_bank`
lo regenera y lo compara con ese archivo.

El render registra el commit y el banco en `textos{,_en}.json` (`procedencia`). En el comentario de los metadatos
de los MP4 registra además el commit de este repositorio. Para verlo: `ffprobe -show_format haz_matriz.mp4`.

## Cómo regenerar

```bash
pip install -e ".[animacion]"                                  # pyvista, vtk, colorcet, matplotlib, pillow; además ffmpeg
python -m electroacoustic_simulator.animacion.matriz.render    # MP4 (es y en) + GIF + fotogramas + storyboard + textos
```

Antes deben existir en AcousticBeamforming `results/matriz_8x8/` y `results/matriz_capitulos/`
(`python experiments/matriz_direccion.py` y `python experiments/matriz_capitulos.py`). Opciones:

- `--idioma es|en|ambos` (ambos por defecto: la escena 3D se calcula una vez para los dos idiomas);
- `--storyboard`: solo `storyboard.md` y `textos{,_en}.json`;
- `--solo-fotogramas`, `--revision`: PNG clave (todos o los cinco de revisión);
- `--instantes 12.5,40`: cuadros sueltos en `revision/`, que no se versiona;
- `--vista-previa`: solo `vista_previa.gif`, a partir de `haz_matriz_en.mp4`. Es el GIF de la cabecera del README:
  15 s en cinco fragmentos (`TRAMOS_VISTA_PREVIA` en `render.py`): la apertura con estela, retardo y suma, el lóbulo de
  rejilla a 3150 Hz, la excursión frente al Xmax y el barrido de dirección. Tiene paleta reducida (128 colores, 10 fps,
  800 px de ancho), así que sus colores son aproximados; la referencia es el MP4;
- `--trabajos 2` (por defecto): segmentos en paralelo. Cada uno usa unos 2,3 GB de memoria y ≈ 2,1 s por cuadro
  con los dos idiomas. Con 4 a la vez, en el entorno donde se generó el video, dos se quedaron sin memoria.

## De dónde sale cada cosa

Todo se lee al ejecutar el render desde la raíz de AcousticBeamforming. `datos.Datos` se niega a continuar si el
SHA-256 del banco o las configuraciones no son los que usaron los resultados publicados.

| En pantalla | Fuente |
|---|---|
| Filtros de cada caso | `results/matriz_capitulos/casos.npz`. Los de la trayectoria salen de `results/matriz_8x8/direcciones.npz`, cuadro a cuadro y sin interpolar. |
| U = g·q de cada cono | g son las ganancias del arreglo dibujado (el 40) en `pc68_sigma_bl_306_n64.npz`. En «unidades idénticas», g = 1. En el cambio de la sección 5, g = 1 salvo en las n primeras unidades de una permutación fija (semilla 0, sin significado físico). |
| Planos de presión instantánea y cúpula de nivel | `propagation.baffled_piston` con U, el radio del pistón y el aire del banco |
| Contraste (mediana y p5–p95 de 80 arreglos de evaluación), máximo simulado, ancho a −3 dB, excursión p95 | `results/matriz_capitulos/resumen.json` y `direcciones.npz` |
| Criterio y dirección del lóbulo de rejilla | `resumen.json` (`rejilla`). El test los recalcula con d, λ y θ0. |
| Desviación de Bl, s a 1 kHz, Xmax | banco y `resumen.json` |

Referencias de la física que se cuenta:

- **Pistón en pantalla infinita, campo lejano.** L. Beranek y T. Mellow, *Acoustics: Sound Fields and
  Transducers*, Academic Press, 2012, ec. 13.101–13.102. El criterio ka < 0,5 para tratar el pistón como fuente casi
  puntual es el del mismo texto.
- **Teorema del producto y lóbulos de rejilla.** Beranek y Mellow, §13.16. Criterio d < λ/(1 + |sin θ0|): con
  d = 89 mm y θ0 = 40° da 2347,6 Hz; a 3150 Hz el lóbulo cae en −35,6°.
- **PC68-4.** Hoja de datos de Dayton Audio: Sd = 21,2 cm², Xmax = 2,0 mm.

## Representación

- **Planos de presión instantánea.**
  - Dos semidiscos a escala real (R = 3 m) que contienen el eje del haz: uno con la horizontal perpendicular a u0 y
    otro con la «vertical».
  - Se dibujan en una rejilla polar: 481 radios por semicírculo y anillos cada 1 cm hasta 0,9 m, luego cada
    2,5 cm. Así el borde exterior y el diámetro son exactos, sin escalones.
  - Color CET-D9 (divergente, cero neutro) de Re{p·e^{jωt}}·r/R relativo a la zona brillante, escala ±2. El
    factor r/R compensa la caída 1/r para que se vea la forma del frente de onda.
  - **Sin dato a menos de 15 cm de cualquier altavoz** (5,8 veces el radio). La opacidad sube de 0 a 1 entre
    15 y 17 cm, siempre sobre puntos válidos.
  - A 15 cm, la fórmula de campo lejano de cada pistón difiere de la integral de Rayleigh en 0,07 dB y 3,7° como
    máximo hasta 3150 Hz. A 4,45 cm la diferencia sería de unos 0,7 dB.
  - A 3150 Hz los planos muestran rayos claros: son los nulos entre lóbulos, no un efecto de muestreo. Con 241 y
    481 radios el patrón es el mismo.
- **Cúpula de nivel.** Nivel a 3 m en dB respecto de la zona brillante, de −30 a +3 dB, CET-L17 invertido. Solo se
  dibuja su mitad lejana, vista por dentro, para que no tape los planos ni la matriz.
- **Cámara.**
  - Como la cúpula muestra solo la mitad lejana, todo el video mira desde detrás de la matriz (acimut > 90°). Así
    la dirección pedida y el lóbulo de rejilla a −35,6° caen en esa mitad; el test lo comprueba cuadro a cuadro.
  - Desde detrás, φ > 0 queda a la izquierda. El panel de filtros se dibuja con la misma orientación y lo rotula
    («vista desde detrás · ← φ +»).
  - En la apertura y el capítulo 7 se muestra el plano que contiene el movimiento del haz en cada tramo, al 45 %
    de opacidad para no tapar la cúpula. Se apaga el que quedaría de canto.
  - La cámara de la apertura (acimut de 134° a 142°, elevación 10°) mantiene el plano visible el 77 % del tiempo.
    Cuando el haz apunta hacia la cámara, cualquier plano que contenga su eje se ve de canto y se desvanece.
- **Estela.** En la apertura y el capítulo 7, una línea ámbar une las direcciones pedidas de los últimos 36 cuadros
  (1,2 s), sin pasar del inicio del tramo.
- **Conos y fasores.** Los conos se colorean con Re{U e^{jωt}}/máx|U|. En el panel, la flecha es el filtro q
  (amplitud y fase) y el color, la velocidad del cono. El panel usa siempre la escala de la matriz 8 × 8: el pistón
  solo ocupa la celda central.
- **Cámara lenta.** Un ciclo de la frecuencia mostrada dura 1 s de video. Cada estado es estacionario.
- **Escalado.** En la parte 3 y siguientes, todos los casos se escalan a la misma presión objetivo en la zona
  brillante, para comparar excursiones. Esto no cambia el contraste ni la forma del haz.

## Panel derecho

Ocupa toda la altura libre, de 40 a 985 px:

1. **«Qué está pasando».**
   - Frases sincronizadas con lo que cambia en la escena, de 15 palabras como máximo, sin ecuaciones.
   - La frase actual va en oscuro y entra con un desplazamiento corto; las dos anteriores, atenuadas.
   - En cada capítulo hay una frase nueva al menos cada 3 s, salvo en el capítulo 7, donde la dirección y su cifra
     cambian en cada cuadro.
2. **Filtros.** Fasores de las 64 unidades, centrados, con su leyenda.
3. **Resultado.**
   - Cifra destacada con su rótulo y hasta dos líneas secundarias.
   - En las secciones 5 y 6, la excursión p95 frente a Xmax, en una barra lineal de 0 a 20 mm. Así se ve
     16,74 mm frente a 2 mm, y 0,021 mm (1 % del Xmax).
   - La tarjeta no aparece mientras no tiene nada que mostrar.

Las frases y las cifras se generan en `textos.eventos` desde los resúmenes publicados. El manifiesto
(`textos{,_en}.json`) las guarda con su instante.

## Lo que el video no muestra (y lo dice)

- Pistones en pantalla infinita, campo lejano de cada pistón, sin acoplamiento mutuo, sin sala ni difracción de
  borde.
- La pantalla se dibuja como un panel de 0,95 m cuyo borde se funde con el fondo.
- Las notas al pie dicen «Simulación, no medición» y «Sin dato a menos de 15 cm de cualquier altavoz».
- No hay mediciones de la matriz: todas las cifras son de simulación con variabilidad de Thiele–Small (desviación
  de Bl del 30,6 %).
- Que el acoplamiento mutuo sea despreciable se comprobó para el arreglo lineal de 16 unidades, no para esta
  matriz (AcousticSourceModeling, `docs/plan_acoplamiento_mutuo.md`).

## Ritmo

Medido sobre el video: diferencia de luminancia (480 × 270) entre cada cuadro y el de un ciclo antes (30 cuadros),
para no contar la oscilación de las ondas. Se marca como quieto lo que no supera 1,5 niveles de gris durante más
de 1,5 s.

| Medida | v2 (138 s) | v3 (92 s) |
|---|---|---|
| Tiempo sin cambio en la imagen (criterio de arriba) | 94,6 s en 14 tramos (el más largo, 13,3 s) | 39,9 s en 15 tramos (el más largo, 5,4 s) |
| Tramo más largo sin cambio de imagen ni de frase | — | 2,5 s |

El criterio de luminancia no ve el cambio de una frase, que ocupa poca área. Por eso la segunda fila corta los
tramos quietos en los instantes del manifiesto: frases, cambios de paso, título de la apertura y líneas del
resumen. En la v3 quedan 16 tramos de 1,6 a 2,5 s sin ningún cambio; ninguno pasa de 3 s. Los números del video en
inglés son los mismos (39,7 s en 14 tramos; 2,5 s como máximo).

## Test

`tests/test_animacion_matriz.py`:

- **(a) Cifras, en los dos idiomas.**
  - Los manifiestos `textos{,_en}.json` son los que escribe el código actual. Registran el commit de
    AcousticBeamforming, con el árbol limpio, y el SHA-256 del banco.
  - Duraciones: 92 s en total y las de cada capítulo. Hay algo nuevo al menos cada 3 s. Al cambiar de paso, la
    cifra destacada anterior se retira.
  - Cada cifra de las frases y de las cifras destacadas coincide con `resumen.json`. ka, el criterio de rejilla,
    la dirección del lóbulo y la excursión frente a Xmax se recalculan.
  - Cada cuadro de la trayectoria coincide con `direcciones.npz`.
  - El cierre coincide con los resúmenes, y estos con los datos que resumen.
  - Ambos idiomas dicen las mismas cifras, y ninguna línea pasa de 15 palabras.
- **(b) Modelo.**
  - En once instantes de control (apertura, cambio a unidades reales a medias incluido), los filtros, el nivel de
    la zona brillante, la cúpula, los dos planos y los conos coinciden con un cálculo independiente con
    `baffled_piston` y las ganancias del banco.
  - Los puntos de los planos están en su plano y del lado de delante de la pantalla. Los válidos son exactamente
    los que distan 15 cm o más de todos los altavoces. La opacidad es 0 fuera y 1 desde 17 cm.
  - La sección 5 pasa de 0 a 64 unidades reales sin retroceder.
  - La apertura recorre cuadros consecutivos del círculo publicado. La estela son las direcciones pedidas
    publicadas.
  - Los colores de la cúpula, la geometría, los colores y la opacidad de los planos (translúcidos en la apertura y
    el capítulo 7), la diana, la estela y los conos de la escena 3D son los del modelo.
  - El plano y la cúpula del fotograma publicado de la parte 3 se leen de los píxeles invirtiendo la tabla de
    colores, y coinciden con el modelo.
  - El signo de φ es coherente en la escena 3D y en el panel de fasores.
  - La dirección pedida, y a 3150 Hz el lóbulo de rejilla, quedan en la mitad visible de la cúpula en todos los
    cuadros.
  - La cúpula y la matriz caben en la zona segura.
  - El lienzo dibuja exactamente lo del manifiesto: rótulo, frases, cifra destacada vigente, excursión y solo las
    tarjetas con contenido.
  - Formato de los MP4: H.264 yuv420p, 1920 × 1080, 30 fps, 92 s, sin audio, con la procedencia en los metadatos.
