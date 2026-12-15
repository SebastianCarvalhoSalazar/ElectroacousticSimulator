"""El núcleo del simulador reproduce los resultados validados de los dos repositorios.

No reimplementa física: cada prueba compara contra el paquete de origen o contra sus resultados
publicados (JSON versionados en esos repositorios).
"""

import json
from pathlib import Path

import numpy as np
import pytest

import acoustic_beamforming
import acoustic_source_modeling
from acoustic_source_modeling.data.loaders import REPO_ROOT as ASM_ROOT
from acoustic_source_modeling.models.source import LoudspeakerSystem
from acoustic_source_modeling.physics.air import AirProperties
from electroacoustic_simulator import array, loudspeaker, presets, tube103

ABF_ROOT = Path(acoustic_beamforming.__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def pc68():
    return presets.pc68()


def test_pc68_preset_matches_published_bank_nominal(pc68):
    """El ajuste del preset es el mismo que generó los bancos publicados."""
    meta = np.load(ABF_ROOT / "data" / "source_banks" / "pc68_sigma_bl_306.npz")["metadata"]
    nominal = json.loads(str(meta))["nominal"]
    for k in ("re", "bl", "mms", "cms", "rms", "sd"):
        assert getattr(pc68.ts, k) == pytest.approx(nominal[k], rel=1e-8)


def test_loudspeaker_delegates_to_source_model(pc68):
    f = loudspeaker.log_frequencies(20, 20000, 50)
    r = loudspeaker.simulate(pc68, f, vg=2.83, r=1.0)
    ref = LoudspeakerSystem(pc68.ts, pc68.coil, AirProperties.from_temperature(20.0)).solve(f, vg=2.83, r=1.0)
    assert np.allclose(r.ze, ref.ze) and np.allclose(r.spl_axis, ref.spl_axis())
    assert np.allclose(r.excursion_peak, ref.excursion_peak)
    assert r.notes == ()


def test_loudspeaker_fit_reproduces_measured_impedance(pc68):
    m = pc68.measurement.band(20, 20000).decimate_log(200)
    r = loudspeaker.simulate(pc68, m.f)
    rel = np.sqrt(np.mean(np.abs(r.ze - m.z) ** 2 / np.abs(m.z) ** 2))
    assert rel < 0.05


def test_voltage_scaling_and_warnings(pc68):
    f = np.array([100.0, 1000.0])
    a, b = loudspeaker.simulate(pc68, f, vg=1.0), loudspeaker.simulate(pc68, f, vg=2.0)
    assert np.allclose(b.spl_axis - a.spl_axis, 20 * np.log10(2))
    assert np.allclose(b.excursion_peak, 2 * a.excursion_peak)
    big = loudspeaker.simulate(presets.peerless(), np.array([50.0]), vg=20.0)
    assert any("Xmax" in n for n in big.notes)
    near = loudspeaker.simulate(pc68, f, r=0.1)
    assert any("campo lejano" in n for n in near.notes)
    t = loudspeaker.simulate(pc68, np.array([100.0, 5000.0]), tube=loudspeaker.TubeSpec(0.2065, 0.0325))
    assert any("ka = 0,5" in n for n in t.notes) and any("modos superiores" in n for n in t.notes)


BOX_JSON = ASM_ROOT / "docs" / "resultados" / "caja_cerrada.json"
needs_box = pytest.mark.skipif(not loudspeaker.HAS_ENCLOSURE,
                               reason="AcousticSourceModeling instalado sin la caja cerrada (physics/enclosure.py)")


@needs_box
def test_box_delegates_to_closed_box(pc68):
    """Con caja, el simulador es LoudspeakerSystem con rear=ClosedBox (aire = profundidad − forro); sin caja, nada cambia."""
    from acoustic_source_modeling.physics.enclosure import ClosedBox, Lining

    f = loudspeaker.log_frequencies(20, 4000, 60)
    air = AirProperties.from_temperature(20.0)
    r = loudspeaker.simulate(pc68, f, box=loudspeaker.BoxSpec(0.089, 0.089, 0.10))
    rear = ClosedBox(0.089, 0.089, 0.10 - 0.0125, lining=Lining(0.0125, 3 * air.z0))
    ref = LoudspeakerSystem(pc68.ts, pc68.coil, air, rear=rear).solve(f, vg=2.83, r=1.0)
    assert np.allclose(r.ze, ref.ze) and np.allclose(r.spl_axis, ref.spl_axis())
    assert np.allclose(r.excursion_peak, ref.excursion_peak)
    assert r.box.air_volume_l == pytest.approx(1000 * 0.089**2 * 0.0875)
    assert r.box.first_axial_mode_hz == pytest.approx(air.c / (2 * 0.0875))
    assert any("modo axial" in n for n in r.notes)
    plain = loudspeaker.simulate(pc68, f)
    assert plain.box is None
    assert np.array_equal(plain.ze, LoudspeakerSystem(pc68.ts, pc68.coil, air).solve(f, vg=2.83, r=1.0).ze)


@needs_box
@pytest.mark.skipif(not BOX_JSON.exists(), reason="AcousticSourceModeling sin docs/resultados/caja_cerrada.json")
@pytest.mark.parametrize("depth", [0.05, 0.10, 0.20])
def test_box_matches_published_closed_box_results(pc68, depth):
    """Alineación y nivel en el eje de la unidad nominal igual que en caja_cerrada.json (89 mm, con forro)."""
    pub = json.loads(BOX_JSON.read_text(encoding="utf-8"))
    u = next(x for x in pub["unidad"] if x["lado_m"] == 0.089 and x["forro"] and x["profundidad_m"] == depth)
    f = np.array(pub["f_denso_hz"])
    r = loudspeaker.simulate(pc68, f, box=loudspeaker.BoxSpec(0.089, 0.089, depth))
    assert r.box.fc == pytest.approx(u["fc_hz"], rel=1e-6)
    assert r.box.qtc == pytest.approx(u["qtc"], rel=1e-6)
    assert r.box.ripple_db == pytest.approx(u["rizado_db"], rel=1e-6)
    assert r.box.air_volume_l == pytest.approx(u["volumen_aire_l"], rel=1e-9)
    assert np.max(np.abs(r.spl_axis - np.array(u["denso"]["spl_1m_db"]))) < 1e-6
    assert np.max(np.abs(1e3 * r.excursion_peak - np.array(u["denso"]["excursion_pico_mm"]))) < 1e-9


@needs_box
def test_box_validation(pc68):
    f = np.array([100.0])
    with pytest.raises(ValueError, match="forro"):
        loudspeaker.simulate(pc68, f, box=loudspeaker.BoxSpec(0.089, 0.089, 0.010))
    with pytest.raises(ValueError, match="no cabe"):
        loudspeaker.simulate(pc68, f, box=loudspeaker.BoxSpec(0.03, 0.089, 0.10))
    t = loudspeaker.simulate(pc68, f, tube=loudspeaker.TubeSpec(0.2065, 0.0325), box=loudspeaker.BoxSpec(0.089, 0.089, 0.1))
    assert t.box.fc is None and t.box.qtc is None  # con tubo no se calcula la alineación


def test_tube_103_matches_published_validation():
    ref = json.loads((ASM_ROOT / "docs" / "resultados" / "validacion_tubo_103.json").read_text(encoding="utf-8"))
    for model in ("zwikker_kosten", "sin_perdidas"):
        r = tube103.simulate(model)
        for k in ("rms", "bias", "std"):
            assert r.stats_mic[k] == pytest.approx(ref["mic_inside"][model]["550-2880"][k], abs=0.005)
            assert r.stats_far[k] == pytest.approx(ref["far_field"][f"{model}/4pi"]["550-2880"][k], abs=0.005)


def test_tube_103_mouth_plane_is_worse_than_mic_position():
    assert tube103.simulate(mic_position=0.0).stats_mic["std"] > tube103.simulate().stats_mic["std"] + 1.0
    with pytest.raises(ValueError):
        tube103.simulate(mic_position=2.0)


def test_bank_through_contract_reproduces_published_bank(pc68):
    """Con la semilla y el σ publicados, el banco en memoria es el publicado."""
    b = array.make_bank(pc68, 0.306, 16, n_arrays=120, seed=2026 + 306)
    ref = np.load(ABF_ROOT / "data" / "source_banks" / "pc68_sigma_bl_306.npz")
    assert np.allclose(b.u, ref["U"], rtol=1e-8, atol=0)
    assert b.metadata["format_version"] == 1


def test_design_matches_published_example(pc68):
    b = array.make_bank(pc68, 0.306, 16, n_arrays=120, seed=2026 + 306)
    d = array.design(b, array.ArraySpec(), 1.0, "robust")
    ref = json.loads((ABF_ROOT / "results" / "diseno_pc68" / "diseno.json").read_text(encoding="utf-8"))
    for mine, theirs in zip(d.performance, ref["performance"]):
        assert mine["actual"]["AC_dB"]["p50"] == pytest.approx(theirs["actual"]["AC_dB"]["p50"], abs=1e-6)
        assert mine["at_target"]["voltage_max_rms"] == pytest.approx(theirs["at_target"]["voltage_max_rms"], rel=1e-6)


def test_enforced_xmax_matches_published_example(pc68):
    """Con el Xmax del PC68-4 (2,0 mm, ficha técnica) impuesto reproduce el ejemplo publicado de
    AcousticBeamforming."""
    b = array.make_bank(pc68, 0.306, 16, n_arrays=120, seed=2026 + 306)
    d = array.design(b, array.ArraySpec(), 1.0, "robust", compare=(), xmax_m=pc68.xmax_m,
                     enforce_limits=True)
    ref = json.loads((ABF_ROOT / "results" / "diseno_pc68_xmax" / "diseno.json").read_text(encoding="utf-8"))
    assert pc68.xmax_m == ref["limits"]["xmax_m"] == 2.0e-3
    assert d.report["enforce_limits"] and ref["enforce_limits"]
    for mine, theirs in zip(d.performance, ref["performance"]):
        assert mine["bounded"]["active"] == theirs["bounded"]["active"]
        assert mine["actual"]["bright_rms_pa"]["p50"] == pytest.approx(theirs["actual"]["bright_rms_pa"]["p50"],
                                                                       rel=1e-6)
        assert mine["excursion_peak_m"]["p95_max_unit"] <= pc68.xmax_m * 1.02


def test_field_map_matches_design_at_receivers(pc68):
    """El mapa usa la misma propagación que el diseño: en el radio de los receptores, el nivel en la
    dirección del haz coincide con la presión de diseño en el receptor brillante central."""
    b = array.make_bank(pc68, 0.05, 16, n_arrays=60)
    spec = array.ArraySpec()
    d = array.design(b, spec, 1.0, "robust", n_estimation=20, compare=())
    fm = array.field_map(b, spec, d, 1000.0, n=401, half_width=3.0)
    geo = spec.geometry()
    i0 = int(np.flatnonzero(geo.bright)[1])
    rx, ry = geo.receivers[i0, :2]
    ix, iy = np.argmin(np.abs(fm.x - rx)), np.argmin(np.abs(fm.y - ry))
    from acoustic_beamforming.propagation import baffled_piston
    air = b.metadata["air"]
    pt = np.array([[fm.x[ix], fm.y[iy], 0.0]])
    p = baffled_piston(geo.sources, pt, 1000.0, b.radius, c=air["c"], rho=air["rho"]) @ d.q[9]
    assert fm.spl[iy, ix] == pytest.approx(20 * np.log10(abs(p[0]) / 20e-6), abs=1e-9)
    assert np.isnan(fm.spl[0, np.argmin(np.abs(fm.x))])  # junto a la fuente central: recortado


def test_versions_are_importable():
    assert acoustic_source_modeling.__version__ and acoustic_beamforming.__version__


def _visible(fig, ann):
    """El rótulo cae dentro del rango de los datos (en log10 si el eje es logarítmico)."""
    for c in ("x", "y"):
        ref = getattr(ann, c + "ref")
        if ref.endswith("domain") or ref == "paper":
            continue
        axis = fig.layout.xaxis if c == "x" else fig.layout.yaxis
        v = np.concatenate([np.asarray(getattr(t, c), float) for t in fig.data])
        v = v[np.isfinite(v)]
        rng = axis.range
        if axis.type == "log":
            v = np.log10(v[v > 0])
        lo, hi = (min(rng), max(rng)) if rng else (v.min(), v.max())
        if not lo - 0.5 <= getattr(ann, c) <= hi + 0.5:
            return False
    return True


def test_annotations_inside_log_axes():
    """Regresión: en ejes log Plotly ubica rótulos en log10; todos deben quedar a la vista."""
    pytest.importorskip("plotly", reason="las figuras son del extra [app]")
    from electroacoustic_simulator import plots

    r = tube103.simulate("zwikker_kosten", 0.03)
    figs = [plots.tube_comparison(r.f, r.model_mic_db, r.meas_mic_db, "t", band=tube103.TRUSTED)]
    sp = presets.pc68()
    res = loudspeaker.simulate(sp, loudspeaker.log_frequencies(10, 20000, 200))
    figs.append(plots.excursion(res.f, res.excursion_peak, xmax=1e-3))
    bank = array.make_bank(sp, 0.05, 8, n_arrays=30)
    d = array.design(bank, array.ArraySpec(n_sources=8, spacing=0.2), n_estimation=10, xmax_m=1e-3, voltage_rms=5)
    figs += [plots.drive_at_target(d, "voltage"), plots.drive_at_target(d, "excursion"), plots.contrast(d)]
    n = 0
    for fig in figs:
        for ann in fig.layout.annotations:
            n += 1
            assert _visible(fig, ann), ann.text
    assert n >= 5


def test_fir_between_design_bins(pc68):
    """Peor caso de interpolación: el FIR (2048 coef., Tukey) evaluado a medio bin de la rejilla de diseño,
    con las mismas unidades y arreglos no usados en el diseño, queda a menos de 0,5 dB de contraste y
    1 dB de nivel del diseño ideal en esas frecuencias, en toda la banda de control. El ideal lleva la
    misma ecualización (desde 200 Hz, por defecto) interpolada en esas frecuencias."""
    from acoustic_beamforming.fir import FIRSpec

    spec = FIRSpec()
    n_fft = array.fir_fft_size(spec.fs, spec.taps)
    grid = array.fir_grid(spec, n_fft)
    df = spec.fs / n_fft
    half = grid + df / 2
    half = half[(half >= spec.edges[1]) & (half <= spec.edges[2])]
    seed = 2026 + 306
    bank = array.make_bank(pc68, 0.306, 16, 120, seed=seed, f=grid)
    between = array.make_bank(pc68, 0.306, 16, 120, seed=seed, f=half)
    d = array.fir(bank, array.ArraySpec(), spec, 1.0, "robust", 40, xmax_m=pc68.xmax_m, enforce_limits=True,
                  check_bank=between)
    s = d.report["check_summary"]
    assert len(d.report["check"]) == half.size > 350
    assert s["max_abs_dAC_dB"] < 0.5 and s["max_abs_dlevel_dB"] < 1.0
    # con la ecualización por defecto, 1 Pa de entrada supera Xmax: el reporte da la entrada que lo respeta
    mi = d.report["max_input"]
    assert mi["pa"] < 1 and d.report["max_excursion_p95_m"] * mi["pa"] == pytest.approx(pc68.xmax_m)


def test_fir_matches_published_example(pc68):
    """El FIR de la app reproduce el ejemplo publicado de AcousticBeamforming (results/fir_pc68)."""
    from acoustic_beamforming.fir import FIRSpec

    spec = FIRSpec()
    grid = array.fir_grid(spec, array.fir_fft_size(spec.fs, spec.taps))
    ref = json.loads((ABF_ROOT / "results" / "fir_pc68" / "fir.json").read_text(encoding="utf-8"))
    assert np.allclose(grid, [b["f_Hz"] for b in ref["bins"]])
    seed = 2026 + 306
    d = array.fir(array.make_bank(pc68, 0.306, 16, 120, seed=seed, f=grid), array.ArraySpec(), spec, 1.0, "robust",
                  40, xmax_m=pc68.xmax_m, enforce_limits=True, check_bank=array.make_bank(pc68, 0.306, 16, 120, seed=seed))
    for k in ("max_abs_dAC_dB", "max_abs_dlevel_dB"):
        assert d.report["check_summary"][k] == pytest.approx(ref["check_summary"][k], abs=1e-4)
    for mine, theirs in zip(d.report["third_octaves"], ref["third_octaves"]):
        assert mine["AC_dB"]["p50"] == pytest.approx(theirs["AC_dB"]["p50"], abs=1e-4)
        assert mine["bright_rms_pa"]["p50"] == pytest.approx(theirs["bright_rms_pa"]["p50"], abs=1e-4)
    assert d.report["eq"]["low_hz"] == ref["eq"]["low_hz"] == 200  # ecualización por defecto
    assert d.report["max_input"]["pa"] == pytest.approx(ref["max_input"]["pa"], rel=1e-4)
