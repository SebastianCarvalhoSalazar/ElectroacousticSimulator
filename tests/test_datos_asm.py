"""Mediciones de AcousticSourceModeling leídas con rutas explícitas desde el clon editable."""

import numpy as np
import pytest

from electroacoustic_simulator import datos_asm


def test_measurements_come_from_the_editable_clone():
    assert (datos_asm.ASM_ROOT / "pyproject.toml").exists()
    fa, tu, t = datos_asm.pc68_free_air(), datos_asm.pc68_tube_206(), datos_asm.tube_103()
    assert fa.source == "ZE_Aire_Libre_5gr.txt" and fa.f.size == 65534
    assert tu.source == "ZE_Tubo_20.6CM.txt" and tu.f.size == 65534
    np.testing.assert_array_equal(t.f, np.arange(1.0, 3201.0))


def test_missing_clone_says_how_to_install(monkeypatch, tmp_path):
    monkeypatch.setattr(datos_asm, "MEDICIONES", tmp_path / "site-packages" / "legacy")
    for fn in (datos_asm.pc68_free_air, datos_asm.pc68_tube_206, datos_asm.tube_103):
        with pytest.raises(FileNotFoundError, match="pip install -e <ruta>/AcousticSourceModeling"):
            fn()
