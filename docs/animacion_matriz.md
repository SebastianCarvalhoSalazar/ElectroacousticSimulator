# Animación 3D (v2): dirigir el sonido con una matriz 8 × 8, de punta a punta

**Estado: en revisión.** El storyboard y los fotogramas clave están publicados; el video de 138 s se renderiza
cuando se aprueben. La v1 (44 s, globo de directividad) queda en el historial de git (commit 479e9fc) y se retiró
del árbol porque el código actual ya no la regenera.

Video previsto de 138 s, 1920 × 1080, 30 fps, sin audio, en español (`haz_matriz.mp4`) y en inglés
(`haz_matriz_en.mp4`), con las mismas cifras. Explica el problema completo en nueve partes:

| Parte | Qué se ve | Caso publicado |
|---|---|---|
| Gancho (6 s) | El haz barriendo en horizontal | trayectoria, `results/matriz_8x8/` |
| 1. El problema (14 s) | Zona brillante y oscura; definición del contraste | configuración |
| 2. Un altavoz (12 s) | Pistón a 1 kHz, ka = 0,48: casi omnidireccional | `piston` |
| 3. Superposición (16 s) | En fase (haz al frente) y retardo y suma (haz a 40°) | `en_fase`, `retardo_suma` |
| 4. Límites físicos (18 s) | 250 Hz (haz ancho), 1 kHz, 3150 Hz (lóbulo de rejilla) | `robusto_250/1000/3150`, `rejilla` |
| 5. Altavoces reales (16 s) | El filtro sin robustez, con unidades idénticas y con unidades reales | `sin_robustez` |
| 6. Diseño robusto (12 s) | PM robusto con las mismas unidades reales | `robusto_1000` |
| 7. Dirección a voluntad (36 s) | Barridos, diagonales y círculo; un diseño por cuadro | trayectoria |
| Resumen (8 s) | Cifras del recorrido | `resumen.json` de ambos experimentos |

Código: `src/electroacoustic_simulator/animacion/matriz/`:

- `datos.py`: lee los resultados y calcula los campos;
- `guion.py`: capítulos, pasos, estados y cámara;
- `textos.py`: textos en español e inglés;
- `escena3d.py`: escena PyVista;
- `render.py`: lienzo, manifiestos y video.

Plan por capítulo: [`results/animacion_matriz/storyboard.md`](../results/animacion_matriz/storyboard.md).

## Cómo regenerar

```bash
pip install -e ".[animacion]"                                  # pyvista, vtk, colorcet, matplotlib, pillow; además ffmpeg
python -m electroacoustic_simulator.animacion.matriz.render    # MP4 (es y en) + fotogramas + storyboard + textos
```

Antes deben existir en AcousticBeamforming `results/matriz_8x8/` y `results/matriz_capitulos/`
(`python experiments/matriz_direccion.py` y `python experiments/matriz_capitulos.py`). Opciones:

- `--idioma es|en|ambos` (ambos por defecto: la escena 3D se calcula una vez para los dos idiomas);
- `--storyboard`: solo `storyboard.md` y `textos{,_en}.json`;
- `--solo-fotogramas`, `--revision`: PNG clave (todos o los cinco de revisión);
- `--instantes 12.5,40`: cuadros sueltos en `revision/`, que no se versiona;
- `--trabajos 4`: segmentos en paralelo.

## De dónde sale cada cosa

Todo se lee al ejecutar el render desde la raíz de AcousticBeamforming. `datos.Datos` se niega a continuar si el
SHA-256 del banco o las configuraciones no son los que usaron los resultados publicados.

| En pantalla | Fuente |
|---|---|
| Filtros de cada caso | `results/matriz_capitulos/casos.npz`; los de la trayectoria, `results/matriz_8x8/direcciones.npz` (cuadro a cuadro, sin interpolar) |
| U = g·q de cada cono | g = ganancias del arreglo dibujado (el 40) en `pc68_sigma_bl_306_n64.npz`; g = 1 en «unidades idénticas» |
| Planos de presión instantánea y cúpula de nivel | `propagation.baffled_piston` con U, el radio del pistón y el aire del banco |
| Contraste (mediana y p5–p95 de 80 arreglos de evaluación), máximo simulado, ancho a −3 dB, excursión p95 | `results/matriz_capitulos/resumen.json` y `direcciones.npz` |
| Criterio y dirección del lóbulo de rejilla | `resumen.json` (`rejilla`); el test los recalcula con d, λ y θ0 |
| σ_Bl, s a 1 kHz, Xmax | banco y `resumen.json` |

## Representación

- **Planos de presión instantánea.** Dos semiplanos a escala real (R = 3 m) que contienen el eje del haz: uno con
  la horizontal perpendicular a u0 y otro con la «vertical». Color CET-D9 (divergente, cero neutro) de
  Re{p·e^{jωt}}·r/R relativo a la zona brillante, escala ±2. El factor r/R compensa la caída 1/r para que se vea
  la forma del frente de onda. Sin dato a menos de 15 cm de la pantalla.
- **Cúpula de nivel.** Nivel a 3 m en dB respecto de la zona brillante, −30 a +3 dB, CET-L17 invertido. Solo se
  dibuja su mitad lejana, vista por dentro, para que no tape los planos ni la matriz.
- **Cámara.** Como la cúpula muestra solo la mitad lejana, todo el video mira desde detrás de la matriz (acimut
  > 90°). Así la dirección pedida (φ = 0° o 40°, y el barrido del capítulo 7 en ambos signos de φ y e) y el lóbulo
  de rejilla a −35,6° caen en esa mitad; el test lo comprueba cuadro a cuadro. Desde detrás, φ > 0 queda a la
  izquierda. El panel de filtros se dibuja con la misma orientación y lo rotula («vista desde detrás · ← φ +»).
  En el capítulo 7 se muestra el plano que contiene el movimiento del haz en cada tramo, y se apaga el que
  quedaría de canto.
- **Conos y fasores.** Los conos se colorean con Re{U e^{jωt}}/máx|U|. En el panel, la flecha es el filtro q
  (amplitud y fase) y el color, la velocidad del cono.
- **Cámara lenta.** Un ciclo de la frecuencia mostrada dura 1 s de video. Cada estado es estacionario.
- **Escalado.** En la parte 3 y siguientes, todos los casos se escalan a la misma presión objetivo en la zona
  brillante, para comparar excursiones. Esto no cambia el contraste ni la forma del haz.

## Lo que el video no muestra (y lo dice)

Pistones en pantalla infinita, campo lejano de cada pistón, sin acoplamiento mutuo, sin sala ni difracción de
borde. La pantalla se dibuja como un panel de 0,95 m cuyo borde se funde con el fondo. Las notas al pie dicen
«Simulación, no medición». No hay mediciones de la matriz: todas las cifras son de simulación con variabilidad de
Thiele–Small (σ_Bl = 30,6 %).

## Test

`tests/test_animacion_matriz.py`:

- **(a) Cifras, en los dos idiomas.**
  - Los manifiestos `textos{,_en}.json` son los que escribe el código actual.
  - Cada cifra de cada capítulo coincide con `resumen.json`. ka, el criterio de rejilla y la dirección del lóbulo
    se recalculan.
  - Cada cuadro de la trayectoria coincide con `direcciones.npz`.
  - El cierre coincide con los resúmenes, y estos con los datos que resumen.
  - Ambos idiomas dicen las mismas cifras, y ninguna línea pasa de 15 palabras.
  - El lienzo escribe exactamente los textos del manifiesto.
- **(b) Modelo.**
  - En nueve instantes de control, los filtros, el nivel de la zona brillante, la cúpula, los dos planos y los
    conos coinciden con un cálculo independiente con `baffled_piston` y las ganancias del banco.
  - Los colores de la cúpula, la geometría y los colores de los planos, la diana y los conos de la escena 3D son
    los del modelo.
  - El plano y la cúpula del fotograma publicado de la parte 3 se leen de los píxeles invirtiendo la tabla de
    colores, y coinciden con el modelo.
  - El signo de φ es coherente en la escena 3D y en el panel de fasores.
  - La dirección pedida, y a 3150 Hz el lóbulo de rejilla, quedan en la mitad visible de la cúpula en todos los
    cuadros.
  - La cúpula y la matriz caben en la zona segura.
  - Formato de los MP4: H.264 yuv420p, 1920 × 1080, 30 fps, 138 s, sin audio. Se omite mientras no estén
    renderizados.
