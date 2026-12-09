"""Pruebas de humo de la app: cada página se ejecuta sin excepciones con los valores por defecto."""

from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

APP = Path(__file__).resolve().parents[1] / "src" / "electroacoustic_simulator" / "app"
PAGES = [APP / "Inicio.py", *sorted((APP / "pages").glob("*.py"))]


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.stem)
def test_page_runs(page):
    at = AppTest.from_file(str(page), default_timeout=180).run()
    assert not at.exception, [e.value for e in at.exception]


def test_speaker_page_with_tube():
    at = AppTest.from_file(str(APP / "pages" / "1_Altavoz.py"), default_timeout=120).run()
    at.sidebar.checkbox[0].check().run()
    assert not at.exception
    assert len(at.get("plotly_chart")) == 4


def test_array_page_custom_geometry():
    at = AppTest.from_file(str(APP / "pages" / "3_Arreglo.py"), default_timeout=180).run()
    at.sidebar.slider[0].set_value(8).run()
    assert not at.exception
    assert len(at.get("plotly_chart")) == 5


def test_array_page_with_enforced_xmax():
    at = AppTest.from_file(str(APP / "pages" / "3_Arreglo.py"), default_timeout=180).run()
    xmax = next(w for w in at.sidebar.number_input if w.label.startswith("Xmax"))
    assert xmax.value == pytest.approx(2.0)  # ficha técnica del PC68-4
    box = next(w for w in at.sidebar.checkbox if w.label.startswith("Imponer"))
    assert not box.disabled
    box.check().run()
    assert not at.exception
    assert any("limitado por Xmax" in w.value for w in at.warning)
    assert len(at.get("plotly_chart")) == 5
    assert any(m.label == "Excursión del filtro (p95)" for m in at.metric)


def test_fir_page_defaults():
    """Con los valores por defecto (PC68-4, 48 kHz, 2048 coeficientes, Tukey, Xmax impuesto) la página
    muestra la latencia N/(2·fs), las cuatro figuras, la descarga de coeficientes y la ecualización
    desde 200 Hz."""
    at = AppTest.from_file(str(APP / "pages" / "4_Filtros_FIR.py"), default_timeout=300).run()
    assert not at.exception, [e.value for e in at.exception]
    metrics = {m.label: m.value for m in at.metric}
    assert metrics["Latencia del filtro"] == "21.3 ms"
    assert len(at.get("plotly_chart")) == 4
    assert any(b.label.startswith("Coeficientes (CSV") for b in at.get("download_button"))
    # ecualización desde 200 Hz por defecto: entrada máxima por Xmax y tabla de inicios alternativos
    assert at.checkbox(key="fir_eq").value and at.select_slider(key="fir_eq_low").value == 200.0
    assert metrics["Entrada máxima (Xmax)"].endswith(" Pa")
    table = at.dataframe[0].value
    assert list(table["Inicio [Hz]"]) == ["125", "160", "200 (elegido)", "250", "315"]


def test_fir_page_without_equalization():
    """Sin ecualizar no hay tabla de inicios y el nivel no lleva línea de objetivo."""
    at = AppTest.from_file(str(APP / "pages" / "4_Filtros_FIR.py"), default_timeout=300).run()
    at.checkbox(key="fir_eq").uncheck().run()
    assert not at.exception, [e.value for e in at.exception]
    assert len(at.dataframe) == 0
    assert at.select_slider(key="fir_eq_low").disabled
