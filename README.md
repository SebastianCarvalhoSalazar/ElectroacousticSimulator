# ElectroacousticSimulator

Electroacoustic simulation tool with an interactive visualizer (local Streamlit web app) for
loudspeakers, ducts and loudspeaker arrays. It adds no new physics: it runs
[AcousticSourceModeling](https://github.com/SebastianCarvalhoSalazar/AcousticSourceModeling) and
[AcousticBeamforming](https://github.com/SebastianCarvalhoSalazar/AcousticBeamforming) through their
public interfaces and shows the results next to the measurements they are validated against. The
array path goes through the `.npz` v1 source-bank file contract, written by one package and read by
the other, so the app exercises exactly the same integration as the two repositories.

<a href="results/animacion_matriz/haz_matriz_en.mp4"><img src="results/animacion_matriz/vista_previa.gif" width="100%" alt="Excerpts of the steerable-beam animation: the beam following a circle, delay and sum, a grating lobe at 3150 Hz, cone excursion against Xmax with real units, and free steering"></a>

**Watch the animations** (simulations, not measurements; every number on screen is checked against the published results):

| Animation | English | Spanish |
|---|---|---|
| Steering sound with an 8 × 8 loudspeaker matrix, end to end (92 s; preview above) | [`haz_matriz_en.mp4`](results/animacion_matriz/haz_matriz_en.mp4) | [`haz_matriz.mp4`](results/animacion_matriz/haz_matriz.mp4) |
| 3D walkthrough of the 16-driver array design, from uncontrolled radiation to FIR filters (2 min 12 s) | [`campo_pro_en.mp4`](results/animacion_pro/campo_pro_en.mp4) | [`campo_pro.mp4`](results/animacion_pro/campo_pro.mp4) |
| Pressure field in 2D, stage by stage (2 min 9 s) | — | [`campo.mp4`](results/animacion/campo.mp4) |

How they are built and checked: [Animations](#animations).

<img src="Assets/app_arreglo.png" width="100%" alt="Array page: contrast, achieved level, drive voltage and excursion">

<!-- ecosystem:start (identical in AcousticSourceModeling, AcousticBeamforming and ElectroacousticSimulator) -->
## Ecosystem

Three repositories form one electroacoustic simulation chain. Each can be used on its own; the arrows show what flows between them.

```mermaid
flowchart LR
  ASM["<b>AcousticSourceModeling</b><br/>loudspeaker and duct physics,<br/>validated against measurements"]
  ABF["<b>AcousticBeamforming</b><br/>sound-zone filter design,<br/>robust to unit-to-unit variability"]
  SIM["<b>ElectroacousticSimulator</b><br/>interactive web app<br/>and MCP server for agents"]
  ASM -- "source bank file (.npz v1)" --> ABF
  ASM -- "Python API" --> SIM
  ABF -- "Python API" --> SIM
```

| Repository | Role | Depends on |
|---|---|---|
| [AcousticSourceModeling](https://github.com/SebastianCarvalhoSalazar/AcousticSourceModeling) | Physics: Thiele–Small loudspeaker with LR2 voice coil, piston radiation, lossy ducts (Zwikker–Kosten), Thévenin sources, Monte Carlo source banks | NumPy, SciPy |
| [AcousticBeamforming](https://github.com/SebastianCarvalhoSalazar/AcousticBeamforming) | Array processing: pressure matching (robust, Tikhonov, `pinv`), acoustic contrast control, array design tool, implementable FIR filters, steerable 8 × 8 planar matrix | NumPy, SciPy; reads source banks written by AcousticSourceModeling (file contract, no import) |
| [ElectroacousticSimulator](https://github.com/SebastianCarvalhoSalazar/ElectroacousticSimulator) | Visualizer and MCP server: runs both packages, plots their results next to the measurements and exposes the same simulations as MCP tools for agents | both packages; optional extras: Streamlit and Plotly (`[app]`), MCP Python SDK (`[mcp]`) |

The source-bank contract is specified in `docs/integracion.md`, identical in AcousticSourceModeling and AcousticBeamforming.
<!-- ecosystem:end -->

## Install and run

The base packages are installed from their repositories because the measurements and published
banks used for validation live there:

```bash
git clone https://github.com/SebastianCarvalhoSalazar/AcousticSourceModeling deps/AcousticSourceModeling
git clone https://github.com/SebastianCarvalhoSalazar/AcousticBeamforming deps/AcousticBeamforming
git -C deps/AcousticBeamforming checkout v0.2.2   # tag tested by the CI (public matrix API since v0.2.0)
python -m pip install -e deps/AcousticSourceModeling -e deps/AcousticBeamforming
python -m pip install -e ".[app,dev]"

electroacoustic-sim          # opens the app at http://localhost:8501
python -m pytest -q          # physics consistency + headless app smoke tests
```

Both base repositories are installed from editable clones on purpose: the simulator reads their thesis
measurements, examples and published results, which are not part of the packages (`datos_asm.py` locates the
AcousticSourceModeling clone and reads its measurements with the package's file readers).

The simulation services (`presets`, `loudspeaker`, `array`, `tube103`) depend only on NumPy, SciPy
and the two base packages. The interface is optional and comes in extras:

| Extra | Installs | For |
|---|---|---|
| `[app]` | Streamlit, Plotly | the visualizer (`electroacoustic-sim`); without it the command says which extra is missing |
| `[mcp]` | MCP Python SDK 2.x | the MCP server (see below); it does not install or load Streamlit or Plotly |
| `[animacion]` | Matplotlib, PyVista, VTK, colorcet, Pillow | the animations |
| `[dev]` | pytest | the tests |

`python -m pip install -e ".[mcp,dev]"` and `python -m pytest -q tests/test_extras.py tests/test_core.py tests/test_mcp.py`
check the services and the MCP server without Streamlit or Plotly; the CI runs one job per extra.

The animations need extra packages and `ffmpeg`:

```bash
python -m pip install -e ".[animacion]"
python -m electroacoustic_simulator.animacion.campo        # 2D animation (--still: one frame per stage)
python -m electroacoustic_simulator.animacion.arreglo.render   # 3D animation, 1080p30
python -m electroacoustic_simulator.animacion.arreglo.render --idioma en   # the same, English captions
python -m electroacoustic_simulator.animacion.matriz.render   # steerable-beam animation, Spanish and English
```

## MCP server

The same services are also exposed as an [MCP](https://modelcontextprotocol.io) server, for agents. It is a
second adapter next to the app: it calls `loudspeaker`, `array` and `acoustic_beamforming.matrix`, needs the
`[mcp]` extra and the two base repositories installed in editable mode (as above, with AcousticBeamforming at
`v0.2.0` or later; the CI pins `v0.2.2`), and does not load Streamlit or Plotly. It speaks stdio and logs only to stderr.

```bash
python -m pip install -e ".[mcp]"
electroacoustic-sim-mcp            # or: python -m electroacoustic_simulator.mcp_server
```

Connecting a client (`eas` is just the local name the client gives the server):

- Claude Code: `claude mcp add eas -- electroacoustic-sim-mcp`, then `claude mcp list` should list
  `eas` as Connected. Add `-s project` to write a shared `.mcp.json` instead
  (Claude Code asks each user to approve it).
- Clients that read an `mcpServers` file, such as Claude Desktop's `claude_desktop_config.json`:
  `{"mcpServers": {"eas": {"command": "/absolute/path/to/electroacoustic-sim-mcp", "args": []}}}`. Use the
  absolute path that `which electroacoustic-sim-mcp` prints inside the environment where the package is installed,
  and fully restart the client after editing the file ([official guide](https://modelcontextprotocol.io/docs/develop/connect-local-servers)).
- Several servers on one machine (for example, parallel agents): add `"env": {"OPENBLAS_NUM_THREADS": "1"}` to each
  server entry. By default each server uses every core in OpenBLAS; with three at once on 4 cores the trajectory went
  from about 14 s to over 17 min, and with one thread each it took about 20 s ([`docs/mcp/resultados.md`](docs/mcp/resultados.md)).

| Tool | Does |
|---|---|
| `eas_simular_altavoz` | catalog (PC68-4, Peerless) or parametric loudspeaker, in a baffle, with a front tube or a closed back box |
| `eas_generar_banco` | Monte Carlo bank of units with parameter spread (σ_Bl chosen; other σ from the thesis, unverified) |
| `eas_disenar_arreglo` | robust (or Tikhonov, pseudo-inverse, ACC) line-array design, evaluated on unused arrays |
| `eas_disenar_fir` | robust FIR filters, checked against the ideal design, with the Xmax-limited maximum input |
| `eas_disenar_matriz` | 8 × 8 planar matrix steered to (φ, e): contrast, Xmax and grating lobes |
| `eas_iniciar_trayectoria`, `eas_consultar_trabajo` | the 1080-instant trajectory as a background job (start, then poll) |
| `eas_consultar_resultados` | published results and the assumptions, read verbatim |

Inputs are strict JSON Schemas with units, ranges and the app's defaults. Every result carries the assumptions,
validity range, parameter provenance (for example, σ_Bl = 30.6 % is a design decision, not a measured spread),
the seed and the warnings; `response_format` is `conciso` (default) or `detallado`, and no tool returns large
arrays. The Python SDK 2.3 does not implement the Tasks extension, so the trajectory uses a start/poll pair with
server-issued ids that live in the server's memory for one hour after the job ends. The 3D rendering is not
exposed. Validation (parity with the published results, schemas, MCP Inspector, timings and an agent
evaluation) is in [`docs/mcp/`](docs/mcp/).

## Walkthrough

The app is in Spanish. Every page reads its inputs from the left sidebar and recomputes on change.

### 1. Loudspeaker (`Altavoz`)

Pick a preset (Dayton PC68-4 fitted to its measured impedance, or the Peerless TA6FD00-04 from its
datasheet) or enter your own Thiele–Small parameters. Set drive voltage, distance and temperature,
and optionally load the front of the driver with a tube or close its rear in a sealed box (inner width,
height and depth, with or without the 12.5 mm lining from Beranek and Mellow, ch. 7). The page shows
impedance magnitude and phase (with the REW measurement overlaid for the PC68-4 in free air), on-axis
pressure with the front in an infinite baffle and peak cone excursion, plus fs, Qts, Qes, Qms and Vas.
With a box it overlays the open-baffle curves for comparison and adds the box air volume, f_C, Q_TC,
response ripple and first axial mode. The box is simulated, not measured, and needs the closed-box
module of AcousticSourceModeling; without it the option is disabled. Warnings appear when an input leaves a model's
validity range (ka > 0.5, plane-wave cutoff, near field, Xmax exceeded).

<img src="Assets/app_altavoz.png" width="100%" alt="Loudspeaker page: impedance, phase, on-axis pressure and excursion">

### 2. 1.03 m tube (`Tubo 1m`)

A compression driver characterised as a Thévenin source drives a 1.03 m unflanged tube. Choose the
tube model (Zwikker–Kosten or lossless) and the in-tube microphone position, and compare with the
measurements inside the tube and at 0.5 m. The microphones have no documented calibration
(blocker B8), so the comparison that is valid is spectral shape; the "remove mean offset" option
shows exactly that.

<img src="Assets/app_tubo.png" width="100%" alt="Tube page: modelled and measured spectra inside the tube and in the far field">

### 3. Loudspeaker array (`Arreglo`)

1. Choose the driver and the spread of Bl between units (the other spreads are the thesis values, not
   yet verified: blocker B2).
2. Set the geometry: number of drivers, spacing, receiver radius and bright-zone direction.
3. Choose the design method (robust pressure matching, Tikhonov, `pinv` or acoustic contrast
   control), the target pressure, and optionally Xmax and a voltage limit.
4. Optionally tick "Imponer los límites en el diseño" (robust or Tikhonov): each filter then
   minimizes the same error with the excursion and voltage bounded per driver, instead of only
   warning. The charts add the simple alternative (the unconstrained filter scaled down to fit) for
   comparison. The PC68-4 Xmax defaults to 2.0 mm, the nominal value of the
   [manufacturer spec sheet](https://www.parts-express.com/pedocs/specs/295-150--dayton-audio-pc68-4-specifications.pdf), not measured on the project's units.

The app simulates many arrays of real (randomly varying) units, designs the per-driver filters on
one third of them and evaluates contrast, achieved level, drive voltage and excursion on the rest.
The field map shows the sound pressure level with nominal sources or with one simulated array not
used in the design, on the jet color scale used in the thesis figures (40 dB range, at least six grid
points per wavelength). Filters (CSV) and the design report (JSON) can be downloaded.

<img src="Assets/app_campo.png" width="100%" alt="Array page: sound field map with bright and dark zones">

### 4. FIR filters (`Filtros FIR`)

Turns the array design into one time-domain filter per driver, ready for an audio processor. The
filter input is the desired bright-zone pressure (Pa) and its output is the driver voltage (V).

1. Choose the driver, the Bl spread, the geometry and the method as in the array page; Xmax is
   enforced by default.
2. Choose the filter assumptions: sampling rate, number of taps (latency = taps / (2·fs)), window
   and control band, and the equalization (on by default, from 200 Hz).
3. Read the result: latency, the largest deviation from the ideal per-frequency design (on arrays
   not used in the design, at third-octave centres that are off the FFT grid), out-of-band gain and
   the largest cone excursion, and the maximum input that keeps the excursion within Xmax.
   Coefficients (CSV) and the report (JSON) can be downloaded.

The equalization is one gain shared by all drivers, built into the same filters: it flattens the
median bright-zone level to 1 Pa per pascal of input without changing the contrast. Below the start
frequency it ramps back to 0 dB over half an octave, because Xmax limits the low end. Starting lower
extends the bass but lowers the maximum input; a table compares 125–315 Hz. With the PC68-4 defaults
the published example of AcousticBeamforming gives 0.61 Pa (89.7 dB SPL) from 200 Hz, against 1.0 Pa
without equalization; the app draws its own simulated units, so its figures differ slightly (0.65 Pa
in the screenshot below).
The curve comes from simulated free-field arrays, so it is an assumption, not a measured correction.

<img src="Assets/app_fir.png" width="100%" alt="FIR page: contrast and equalized level against the ideal design, coefficients, magnitude response and the equalization start trade-off table">

### 5. Assumptions (`Supuestos`)

Validity range and reference of each model, open blockers and what is not modelled yet.

## Animations

The three animations are built only from the two libraries: the `acoustic_beamforming` model and the
published results of AcousticBeamforming (designs, Tikhonov oracle, FIR filters, the steerable 8 × 8 matrix), and the PC68-4
datasheet row of the AcousticSourceModeling catalogue (Xmax, Sd). Nothing in them is measured.

**3D animation of a steerable beam, end to end** ([`haz_matriz_en.mp4`](results/animacion_matriz/haz_matriz_en.mp4) in English, [`haz_matriz.mp4`](results/animacion_matriz/haz_matriz.mp4) in Spanish; 92 s, 1920 × 1080, 30 fps; [storyboard](results/animacion_matriz/storyboard.md)). It explains the whole problem with an 8 × 8 matrix of PC68-4 drivers at 89 mm, in nine parts: an opening where the beam follows a circle, the problem, one driver, superposition (in phase, delay and sum), physical limits (250 Hz, 1 kHz, a grating lobe at 3150 Hz), real units with a non-robust filter, the robust design, and free steering. A «What is happening» panel adds a short sentence at least every 3 s, with no equations. It reads the published results of AcousticBeamforming (`results/matriz_capitulos/`, `results/matriz_8x8/`; master commit `43ec4e6`), which the MP4 metadata also record. It draws instantaneous-pressure planes (no data closer than 15 cm to any driver) and a level dome at 3 m computed with `baffled_piston`. The test checks every sentence and figure in both languages against those results, and the rendered fields against the model, also from the pixels (`tests/test_animacion_matriz.py`). Details: [`docs/animacion_matriz.md`](docs/animacion_matriz.md) (Spanish).

**3D animation of the design** ([`results/animacion_pro/campo_pro.mp4`](results/animacion_pro/campo_pro.mp4), 1920 × 1080, 30 fps, 2 min 12 s, Spanish captions; English captions: [`results/animacion_pro/campo_pro_en.mp4`](results/animacion_pro/campo_pro_en.mp4)). The preview below has four short excerpts: the broadband pulse steered to 115°, robust pressure matching at 1 kHz, the cones moving against their Xmax at 125 Hz, and the FIR pulse. The preview is a reduced-palette GIF, so its colours are approximate. The MP4 is the reference: its colour scale is exact, and the test reads the field back from the rendered pixels and checks it against the model. Click the preview to open the video.

<a href="results/animacion_pro/campo_pro.mp4"><img src="results/animacion_pro/vista_previa.gif" width="100%" alt="Excerpts of the 3D animation: broadband pulse steered to 115°, robust pressure matching at 1 kHz, cone excursion against Xmax at 125 Hz, FIR pulse"></a>

It follows nine stages, from uncontrolled radiation to the FIR filters with equalization. Each stage shows the pressure field on the horizontal plane, a vertical section along the beam axis, the level on the receivers, each driver's signal and the contrast so far.

- **Model.** The far-field baffled-piston model of AcousticBeamforming: no room, no reflections and no edge diffraction.
- **Near field.** The region closer to a driver than 10·max(a, ka²/2) is grey, because the model does not hold there.
- **Scales.** The colour scale and the time scale are always on screen. The colour map is CET-D9, perceptually uniform with a neutral zero.
- **Cones.** Cone motion is proportional to the computed excursion, and the exaggeration factor is shown.
- **Checks.** Every number on screen is checked against the published results. The rendered field is checked against the model at control points: harmonic field and pulse (`tests/test_animacion_arreglo.py`).
- **Details.** Design decisions and validation are in [`docs/animacion_arreglo.md`](docs/animacion_arreglo.md) (Spanish).

**Animated pressure field, 2D** ([`results/animacion/campo.mp4`](results/animacion/campo.mp4), Spanish captions). It walks through the project with the same model and data: uncontrolled radiation, the original unregularized pressure matching with ideal drivers, the same filter with real (simulated) drivers, Tikhonov, robust pressure matching, Xmax enforced at 125 Hz, the final design (σ_Bl = 30.6 %) evaluated at σ_Bl = 2–30.6 %, and the FIR filters with and without equalization. Each stage explains, step by step, what changes and why it improves: for example, the original filter needs neighbouring drivers in near phase opposition with signals up to 73 dB above plain radiation, so a few percent of driver spread leaves most of that energy uncancelled; the robust design asks about 80 dB less of the drivers for the same level, with a regularization equivalent to β ≈ 0.029, the same order as the best β chosen a posteriori. Two final stages show the implementable filters with a broadband pulse: the published 2048-tap FIR filters (the pulse travels through each driver's filter and is steered to 115°), then the same filters with the common equalization, which leaves the contrast at every frequency unchanged and brings the bright-zone level to 0.95–1.00 Pa from 200 Hz to 4 kHz; the pulse error at the bright zone drops from 31 % to 10 %. It shows the instantaneous pressure on the horizontal control plane and on a vertical plane 3.5 m from the baffle, the level on the 3 m receiver arc, the amplitude and phase of each driver's signal, and the median contrast of each stage. The stage numbers are checked against the published results (`tests/test_animacion.py`).

## Limits

Everything shown is simulated. Array results depend on unit-to-unit spreads that are not yet
verified (B2) and ignore mutual radiation coupling; the PC68-4 Xmax is the manufacturer's nominal
value, not measured. See [`docs/supuestos.md`](docs/supuestos.md).

## Documentation (Spanish)

- [`docs/arquitectura.md`](docs/arquitectura.md): modules, data flow and tests.
- [`docs/supuestos.md`](docs/supuestos.md): assumptions, validity and open blockers.

## Citation

S. Carvalho Salazar and F. Carvajal Sánchez, *Evaluación del efecto de la variabilidad de los
parámetros Thiele Small en un arreglo lineal de altavoces a través de un modelo analítico de fuente
acústica*, undergraduate thesis (sound engineering), 2020. DOI:
[10.13140/RG.2.2.25151.74407](https://doi.org/10.13140/RG.2.2.25151.74407).

## License

[MIT](LICENSE), like AcousticSourceModeling and AcousticBeamforming.
