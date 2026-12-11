# Animación 3D: el haz de la matriz 8 × 8 que se dirige a voluntad

Video de 44 s (1920 × 1080, 30 fps, sin audio). Muestra una matriz 8 × 8 de Dayton PC68-4 a 89 mm, a 1 kHz,
que dirige su haz a lo largo de una trayectoria. Los filtros robustos se recalculan para cada dirección.

Partes:

- 4 s de título;
- seis tramos de la trayectoria (36 s): al frente, barrido horizontal, barrido vertical, diagonales, círculo y
  vuelta al frente;
- 4 s de cierre con las cifras del recorrido completo.

Código: `src/electroacoustic_simulator/animacion/matriz/` (`datos.py` lee y calcula; `render.py` dibuja).
Plan cuadro a cuadro: [`results/animacion_matriz/storyboard.md`](../results/animacion_matriz/storyboard.md).

## Cómo regenerar (un solo comando)

```bash
pip install -e ".[animacion]"                                  # pyvista, vtk, colorcet, matplotlib, pillow; además ffmpeg
python -m electroacoustic_simulator.animacion.matriz.render    # MP4 + fotogramas clave + storyboard + textos.json
```

Antes deben existir los resultados publicados en AcousticBeamforming (`python experiments/matriz_direccion.py`
en ese repositorio). Opciones:

- `--storyboard`: solo `storyboard.md` y `textos.json`, en unos 2 s.
- `--solo-fotogramas`: solo los PNG clave.
- `--instantes 8.37,31.5`: cuadros sueltos en `revision/`, que no se versiona.
- `--trabajos 4`: segmentos en paralelo, que se concatenan sin recodificar.
- `--res 720`.

Salidas en `results/animacion_matriz/`:

- `haz_matriz.mp4`;
- `fotogramas/*.png`;
- `storyboard.md`;
- `textos.json`: todos los textos del video, los fijos y los de cada uno de los 1320 cuadros. Lo usa el test.

## De dónde sale cada cosa

Todo se lee al ejecutar el render, desde la raíz de AcousticBeamforming (instalación editable). Si el banco o la
configuración no son los que usaron los resultados publicados, `datos.Datos` se niega a continuar: compara el SHA-256
del banco y la configuración con `resumen.json`.

| En pantalla | Fuente |
|---|---|
| Dirección pedida (φ, e) en cada cuadro; nombres y parámetros de los tramos | `examples/matriz_8x8.json` y `direcciones.npz` (`phi`, `e`, `segmento`) |
| Filtros de cada cuadro | `direcciones.npz` (`q`, m³/s), sin interpolar: el cuadro k del video usa el cuadro k publicado |
| Velocidad de volumen de cada cono, U = g·q | g = ganancias del arreglo dibujado (el 40, primero de evaluación) en `pc68_sigma_bl_306_n64.npz` |
| Globo, mapa del hemisferio, planta y corte vertical | `propagation.baffled_piston` con U, el radio del pistón y el aire del banco |
| Nivel de referencia de la zona brillante | `direcciones.npz` (`p_brillante`); el test lo recalcula |
| «Máximo simulado» y «a X° de la pedida» | `direcciones.npz` (`pico_phi`, `pico_e`, `dif_deg`); el test comprueba que es el máximo del mapa dibujado |
| Contraste: mediana, p5–p95 y arreglo dibujado | `direcciones.npz` (`contraste`, 80 arreglos de evaluación × 6000 direcciones) |
| Cierre | `resumen.json` (`contraste_p50_dB`, `dif_deg`) |
| 8 × 8, 89 mm, 1 kHz, 64 altavoces, 3 m, 80 arreglos, 6000 direcciones, σ_Bl = 30,6 % | configuración y metadatos del banco |

## Lo que el video no muestra (y lo dice)

El modelo es el de AcousticBeamforming: pistones en pantalla infinita, campo lejano de cada pistón y sin
acoplamiento mutuo. No hay sala, suelo, reflexiones ni difracción de borde. Por eso:

- el globo y los campos están solo en el hemisferio frontal;
- la pantalla se dibuja como un panel de 1,15 m cuyo borde se funde con el fondo, para no sugerir un borde
  que el modelo no tiene;
- cada cuadro es el régimen estacionario de su dirección: no se simula el transitorio al cambiar de filtro,
  y el video lo dice en la leyenda;
- las notas al pie dicen «Simulación, no medición» y enumeran el modelo.

## Decisiones

- **Convención de ángulos.** φ > 0 hacia la derecha del oyente, es decir, −x del modelo (`steering.direction`);
  e > 0 hacia arriba. Todas las vistas se dibujan desde el frente:
  - el mapa, con φ creciendo hacia la derecha;
  - la planta, con la matriz arriba y el lado del oyente abajo;
  - el inserto, con la cámara en +y;
  - la escena 3D, con cámaras del lado frontal.

  El test comprueba el signo en las cuatro vistas.
- **Globo.**
  - Radio lineal en |p|/p_brillante, a 3 m. El valor 1,25 corresponde al radio máximo, R = 1,5 m de escena,
    igual en todo el video; los lóbulos más fuertes se recortan a ese radio.
  - Color: nivel en dB respecto de la zona brillante, de −30 a +3 dB, con CET-L17 invertido (secuencial,
    perceptualmente uniforme).
  - Opacidad: 90 %, y 20 % en el plano cercano.
  - Un radio en dB exageraba los lóbulos débiles: el globo parecía una «flor».
- **Presión instantánea y conos.**
  - Mapa CET-D9 (divergente, cero neutro).
  - La presión se escala por r/3 m y se refiere a la zona brillante, en la escala ±2.
  - Gris: sin dato, a menos de 15 cm de la pantalla o fuera del radio de 3 m.
  - Los conos se colorean con Re{U e^{jωt}}/máx|U|, donde el máximo es el de toda la trayectoria, para que
    el color sea comparable entre cuadros. La fase usa el tiempo del video, así que es continua.
- **Cámara lenta.** Un ciclo de 1 kHz dura 1 s de video.
- **Cámara.**
  - Una dirección por tramo, con el lóbulo de perfil:
    - desde arriba en el barrido horizontal;
    - de lado en el vertical;
    - perpendicular al plano de cada diagonal;
    - tres cuartos en el círculo.
  - Transiciones de 1,4 s.
  - Distancia y foco ajustados en cada cuadro para que matriz, globo y diana quepan en una zona segura que
    deja libres el rótulo y el inserto. Luego se suavizan, y se corrigen donde el suavizado sacaría algo de
    esa zona. El test lo comprueba en todos los cuadros fuera del plano cercano.
- **Plano cercano.** Excepción aprobada: 2,4 s dentro del tramo del círculo, con el globo al 20 % para que se
  vean los conos.
- **Diferencia entre pedido y simulado.** Se muestra siempre:
  - la cruz ámbar marca la dirección pedida y el círculo, el máximo de |p| del arreglo dibujado;
  - debajo aparece «a X° de la pedida»;
  - el anillo ámbar del mapa es la zona brillante de evaluación (5°).
- **Un arreglo dibujado, 80 evaluados.** El campo es el de una realización (el arreglo 40). El contraste se da
  como mediana, p5–p95 y valor del arreglo dibujado sobre los 80 arreglos de evaluación, que no se usaron para
  estimar μ y σ².
- **Estilo.**
  - Fondo #f4f4f2, tipografía Inter, acento ámbar #c77d00.
  - Materiales PBR con textura de entorno en las partes fijas de la matriz.
  - Phong en las superficies con datos (conos, globo, diana), para que su color sea el dato.
  - SSAO, SSAA y fundidos.
  - Textos de 15 palabras o menos, coma decimal.

## Limitaciones de las cifras

- El máximo simulado se busca en una rejilla de 1° (la de AcousticBeamforming). La diferencia con la dirección
  pedida está cuantizada: la mediana de 1,0° del cierre refleja en parte ese paso.
- Las cifras son de simulación con variabilidad de Thiele–Small (σ_Bl = 30,6 %). No hay mediciones de la matriz.

## Diferencias con la vista previa

La vista previa (fuera del repositorio) usaba otra realización de las 64 unidades, muestreada aparte con otra
semilla, y otra regularización numérica. La versión final usa:

- el banco de 64 unidades generado por AcousticSourceModeling (semilla 2332; las 16 primeras unidades de cada
  arreglo son las del banco de 16);
- el PM robusto de AcousticBeamforming.

Por eso cambian las cifras. Con φ = 50° pedido, la vista previa daba el máximo en 47° (a 3,0°) con 14,9 dB, y la
versión final lo da en 46° (a 4,0°), también con 14,9 dB de mediana. Ninguna de las dos es una medición.

## Test

`tests/test_animacion_matriz.py`:

- **(a) Cifras.**
  - Los textos fijos salen de la configuración, el banco y `resumen.json`, y `resumen.json` resume `direcciones.npz`.
  - En los 1320 cuadros, cada cifra coincide con `direcciones.npz`, y cada cuadro publicado aparece exactamente
    en su instante.
  - Los artistas del lienzo escriben exactamente los textos del manifiesto.
  - Ninguna línea pasa de 15 palabras.
- **(b) Modelo.**
  - En siete cuadros de control, el nivel de la zona brillante, el globo, el mapa, la planta, el corte vertical y
    los conos coinciden con un cálculo independiente con `baffled_piston` y las ganancias del banco, a menos
    de 10⁻⁹.
  - El máximo del mapa es el publicado.
  - El mapa y la planta de dos fotogramas publicados se leen de los píxeles invirtiendo la tabla de colores, y
    coinciden con el modelo.
  - La malla del globo y los colores de la escena 3D son los del modelo.
  - El signo de φ es el mismo en todas las vistas.
  - En todos los cuadros fuera del plano cercano, matriz, globo y diana caben en la zona segura.
  - El MP4 es H.264 yuv420p, 1920 × 1080, 30 fps, 44 s, sin audio.
