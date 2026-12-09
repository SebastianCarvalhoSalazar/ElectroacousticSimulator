# ElectroacousticSimulator

Electroacoustic simulation tool with an interactive visualizer (local Streamlit web app) for
loudspeakers, ducts and loudspeaker arrays. It builds on two packages, each validated against
measurements in its own repository:

- [AcousticSourceModeling](https://github.com/SebastianCarvalhoSalazar/AcousticSourceModeling):
  lumped-parameter loudspeaker model (Thiele–Small, LR2 voice coil, piston radiation), lossy ducts
  (Zwikker–Kosten), Thévenin sources and Monte Carlo source banks.
- [AcousticBeamforming](https://github.com/SebastianCarvalhoSalazar/AcousticBeamforming):
  sound-zone filter design (robust pressure matching, Tikhonov, `pinv`, acoustic contrast control)
  with sources that vary from unit to unit.

This repository adds no new physics: it orchestrates both packages through their public interfaces
(the array path goes through the `.npz` v1 source-bank contract, written by one package and read
by the other) and shows the results next to the measurements they are validated against.

## Pages

| Page | What it simulates | Compared with |
|---|---|---|
| Altavoz | Electrical impedance, on-axis pressure, cone excursion; optional duct on the front | Measured free-air impedance of the PC68-4 (REW) and the 20.6 cm duct measurement |
| Tubo 1,03 m | 1.03 m duct driven by a measured Thévenin source | Measured pressure inside the duct and at 0.5 m (shape only: no calibration, blocker B8) |
| Arreglo | Source bank → per-loudspeaker filters → contrast, level, drive voltage, excursion, sound-field map | Reproduces the published AcousticBeamforming design example |
| Supuestos | Validity range of each model and open blockers | — |

Everything shown is simulated. Array results depend on unit-to-unit spreads (σ) that are not yet
verified (blocker B2) and ignore mutual radiation coupling. See [`docs/supuestos.md`](docs/supuestos.md).

## Install and run

The base packages are installed from their repositories because the measurements and published
banks used for validation live there:

```bash
git clone https://github.com/SebastianCarvalhoSalazar/AcousticSourceModeling deps/AcousticSourceModeling
git clone https://github.com/SebastianCarvalhoSalazar/AcousticBeamforming deps/AcousticBeamforming
python -m pip install -e deps/AcousticSourceModeling -e deps/AcousticBeamforming
python -m pip install -e ".[dev]"

electroacoustic-sim          # opens the app at http://localhost:8501
python -m pytest -q          # 18 tests: physics consistency + headless app smoke tests
```

## Documentation (Spanish)

- [`docs/arquitectura.md`](docs/arquitectura.md): modules, data flow and tests.
- [`docs/supuestos.md`](docs/supuestos.md): assumptions, validity and open blockers.

## Citation

S. Carvalho Salazar and F. Carvajal Sánchez, *Evaluación del efecto de la variabilidad de los
parámetros Thiele Small en un arreglo lineal de altavoces a través de un modelo analítico de fuente
acústica*, undergraduate thesis (sound engineering), 2020. DOI:
[10.13140/RG.2.2.25151.74407](https://doi.org/10.13140/RG.2.2.25151.74407).
