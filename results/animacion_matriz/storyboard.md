# Storyboard: haz de la matriz 8 × 8

Generado por `python -m electroacoustic_simulator.animacion.matriz.render --storyboard`. Todas las cifras salen de `results/matriz_8x8/` y `examples/matriz_8x8.json` de AcousticBeamforming.

| Tiempo (s) | Tramo | Qué se ve | Cámara |
|---|---|---|---|
| 0–4 | Título | «Un haz que apunta a cualquier dirección». Haz al frente (cuadro 0). | General, acercamiento lento |
| 4,0–6,5 | — Al frente | φ = 0°, e = 0° | General (38°, 20°) |
| 6,5–14,0 | 1 Barrido horizontal | φ de −50° a +50°, e = 0° | Desde arriba (0°, 56°): barrido de perfil |
| 14,0–21,5 | 2 Barrido vertical | e de −40° a +40°, φ = 0° | De lado (62°, 12°): barrido de perfil |
| 21,5–29,0 | 3 Diagonales | φ hasta ±40° y e hasta ±30° a la vez | Normal al plano de cada diagonal |
| 29,0–37,0 | 4 Círculo | 35° alrededor del frente | Tres cuartos (30°, 24°); plano cercano de la matriz 32,0–34,4 s (globo al 20 %) |
| 37,0–40,0 | — Al frente | φ = 0°, e = 0° | General (38°, 20°) |
| 40,0–44,0 | Cierre | Resumen del recorrido: Contraste, mediana de 80 arreglos: 14,8 a 16,3 dB. Máximo simulado a 1,0° de la pedida (mediana); 4,4° como máximo. Simulación, no medición: pantalla infinita, sin acoplamiento mutuo. | General, escena velada |

Elementos permanentes: escena 3D (matriz, globo, rayo y diana), inserto de la matriz vista de frente, tarjeta «Hacia dónde apunta» (mapa del hemisferio con trayectoria fantasma, cifras del cuadro), tarjeta «Presión instantánea» (planta y corte vertical) y notas al pie.

