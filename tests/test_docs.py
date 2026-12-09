"""Los tres repositorios describen el ecosistema con el mismo bloque del README."""

import re
from pathlib import Path

import acoustic_beamforming
from acoustic_source_modeling.data.loaders import REPO_ROOT as ASM_ROOT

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


def test_readme_images_exist():
    for readme in (ROOT / "README.md", Path(ASM_ROOT) / "README.md", ABF_ROOT / "README.md"):
        for src in re.findall(r'<img src="([^"]+)"', readme.read_text(encoding="utf-8")):
            assert not src.startswith("http"), src
            assert (readme.parent / src).is_file(), f"{readme}: falta {src}"
