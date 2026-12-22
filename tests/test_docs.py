"""Coherencia de la documentación entre los tres repositorios: bloque del README, imágenes y documentos compartidos."""

import re
from pathlib import Path

import acoustic_beamforming
from electroacoustic_simulator.datos_asm import ASM_ROOT

ROOT = Path(__file__).resolve().parents[1]
ABF_ROOT = Path(acoustic_beamforming.__file__).resolve().parents[2]
BLOCK = re.compile(r"<!-- ecosystem:start.*?<!-- ecosystem:end -->", re.S)


def _block(readme: Path) -> str:
    m = BLOCK.search(readme.read_text(encoding="utf-8"))
    assert m, f"{readme} no tiene el bloque ecosystem"
    return m.group(0)


def test_ecosystem_block_identical_in_three_readmes():
    own = _block(ROOT / "README.md")
    assert _block(Path(ASM_ROOT) / "README.md") == own
    assert _block(ABF_ROOT / "README.md") == own


RAW = re.compile(r"https://raw\.githubusercontent\.com/SebastianCarvalhoSalazar/([A-Za-z]+)/master/(.+)")


def test_readme_images_exist():
    """Cada imagen de los tres README existe en el repositorio al que pertenece el README.

    Las de AcousticSourceModeling y AcousticBeamforming pueden ir como URL absolutas a master de su propio
    repositorio, porque PyPI muestra el README fuera del repositorio y ahí una ruta relativa queda rota. Una URL
    así debe apuntar al mismo repositorio del README y a un archivo que exista; cualquier otra URL se rechaza.
    """
    repos = {"ElectroacousticSimulator": ROOT, "AcousticSourceModeling": Path(ASM_ROOT),
             "AcousticBeamforming": ABF_ROOT}
    for nombre, raiz in repos.items():
        readme = raiz / "README.md"
        for src in re.findall(r'<img src="([^"]+)"', readme.read_text(encoding="utf-8")):
            m = RAW.fullmatch(src)
            if m:
                assert m.group(1) == nombre, f"{readme}: {src} es de otro repositorio"
                ruta = raiz / m.group(2)
            else:
                assert not src.startswith("http"), f"{readme}: {src}"
                ruta = readme.parent / src
            assert ruta.is_file(), f"{readme}: falta {src}"


def test_documentos_compartidos_identicos():
    """docs/integracion.md (el contrato del banco de fuentes) y docs/referencias.md se declaran idénticos en
    AcousticSourceModeling y AcousticBeamforming; antes se comprobaba a mano y las dos copias de integracion.md
    llegaron a divergir."""
    for nombre in ("integracion.md", "referencias.md"):
        asm = (Path(ASM_ROOT) / "docs" / nombre).read_text(encoding="utf-8")
        abf = (ABF_ROOT / "docs" / nombre).read_text(encoding="utf-8")
        assert asm == abf, f"docs/{nombre} difiere entre AcousticSourceModeling y AcousticBeamforming"
