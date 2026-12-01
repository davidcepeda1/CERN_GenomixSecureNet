from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SYNTHETIC = ROOT / "tests" / "data" / "synthetic.fastq"
DATASET = ROOT / "data" / "SRR020192.fastq"

needs_dataset = pytest.mark.skipif(
    not DATASET.exists(), reason="run ./scripts/fetch_dataset.sh to download SRR020192"
)


@pytest.fixture
def write_fastq(tmp_path):
    """Write raw text to a temporary .fastq file and return its path."""
    def _write(text, name="t.fastq"):
        p = tmp_path / name
        p.write_text(text)
        return p
    return _write
