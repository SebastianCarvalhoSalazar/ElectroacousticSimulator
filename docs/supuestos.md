# Supuestos y validez

Todo lo que muestra el simulador es simulado. Las comparaciones con mediciones solo existen donde
hay medición (impedancia del PC68-4, tubo de 20,6 cm, tubo de 1,03 m).

## Modelos

| Modelo | Vale cuando | Referencia |
|---|---|---|
| Altavoz de parámetros concentrados (Thiele–Small) | excursión pequeña frente a Xmax; por debajo de la ruptura modal del diafragma | Beranek & Mellow (2012), cap. 6 |
| Bobina LR2 | modelo empírico ajustado a una medición | Beranek & Mellow (2012), cap. 6 |
| Pistón en pantalla infinita | pantalla infinita; la presión en el eje es de campo lejano (r ≫ a y r ≫ k·a²/2) | Beranek & Mellow (2012), ec. 13.101–13.102 |
| Caja cerrada en la cara trasera (opcional, página Altavoz) | caja rectangular rígida, una por altavoz, sin fugas; pistón rígido cuadrado equivalente; forro de 12,5 mm con Rf·d = 3ρ0c tomado del libro, no medido; la cara delantera sigue en pantalla infinita; no hay medición del altavoz en caja | Beranek & Mellow (2012), cap. 7, ec. 7.12–7.15; AcousticSourceModeling `docs/caja_cerrada.md` |
| Tubo Zwikker–Kosten | onda plana (por debajo del corte del primer modo) | Beranek & Mellow (2012), §4.22–4.23 |
| Terminación sin pestaña de baja ka | ka < 0,5 | aproximación de baja frecuencia; la impedancia exacta de Levine–Schwinger no está implementada |
| Arreglo | campo lejano de cada pistón; sin acoplamiento mutuo; receptores lejos de cada altavoz | Beranek & Mellow (2012), ec. 13.101–13.102 |
| Filtros FIR | frecuencia de muestreo, banda, coeficientes y ventana elegidos por el usuario (no medidos); ecualización común desde 200 Hz por defecto (objetivo plano, curva calculada con arreglos simulados, no medidos; desactivable); métricas por tercio de octava con espectro plano | muestreo en frecuencia, AcousticBeamforming `docs/fisica.md` §5 y auditoría §2d–2e |

## Bloqueos abiertos

Detalle en AcousticSourceModeling, `docs/auditoria.md`.

- **B1.** La medición con tubo de 20,6 cm valida la resonancia del tubo, no la amplitud ni la carga
  en fs. La elasticidad de la pared (PVC, 3–4 mm) está descartada; quedan la transición de área y
  la vibración del montaje.
- **B2.** Las dispersiones (σ) de Re, Mms, Cms y Rms de la tesis no están verificadas. La página del
  arreglo permite variar σ_Bl, pero las demás σ son las de la tesis.
- **B8.** El nivel absoluto del tubo de 1,03 m no se valida: no hay calibración de los micrófonos. La
  app permite quitar el desfase medio para comparar solo la forma.

## Datos del fabricante

- **Xmax del PC68-4 = 2,0 mm**, de la [ficha técnica](https://www.parts-express.com/pedocs/specs/295-150--dayton-audio-pc68-4-specifications.pdf) (consultada el 2026-12-09).
  Es coherente con Vd = Sd·Xmax = 4,2 cm³ de la misma ficha, así que es la excursión de pico en un
  sentido, la que comparan la app y AcousticBeamforming. Es el valor nominal: no se midió en las
  unidades del proyecto, y la ficha no dice con qué criterio de distorsión se define. La app lo trae
  por defecto, permite cambiarlo y puede imponerlo en el diseño.

## Aún no incluido

- Acoplamiento mutuo de radiación entre altavoces del arreglo.
- Ecualización con la respuesta medida en sitio: la de los filtros FIR se calcula con arreglos simulados
  en campo libre, corrige la mediana y no la variación entre unidades.
- Mediciones de un arreglo real.
- Medición de un altavoz en caja cerrada y caja en las páginas de diseño, FIR y animaciones: la caja solo
  está en la página Altavoz, y sus curvas son simuladas.
