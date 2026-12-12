import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import pytest


@pytest.fixture
def sample_resume() -> Path:
    return ROOT / "tests" / "sample_resume.docx"
