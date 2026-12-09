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
