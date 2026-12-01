import shutil
import subprocess

import pytest

from conftest import DATASET, SYNTHETIC, needs_dataset
from genomix import compress, integrity
from genomix.cli import main


def roundtrip(src, tmp_path, level):
    gz = tmp_path / f"x.l{level}.gz"
    restored = tmp_path / f"x.l{level}.restored"
    info = compress.compress(src, gz, level)
    compress.restore(gz, restored)
    return info, gz, restored


# PV05: levels 1 and 6 restore byte-identical content
@pytest.mark.parametrize("level", [1, 6])
def test_roundtrip_restores_identical_bytes(tmp_path, level):
    info, gz, restored = roundtrip(SYNTHETIC, tmp_path, level)
    assert integrity.verify(SYNTHETIC, restored)["match"]
    assert info["bytes_in"] == SYNTHETIC.stat().st_size
    assert info["bytes_out"] == gz.stat().st_size


@needs_dataset
@pytest.mark.parametrize("level", [1, 6])
def test_roundtrip_on_srr020192(tmp_path, level):
    info, _, restored = roundtrip(DATASET, tmp_path, level)
    assert integrity.sha256_file(restored) == integrity.sha256_file(DATASET)
    assert 0 < info["ratio"] < 1
    assert info["reduction_percent"] == pytest.approx(100 * (1 - info["ratio"]))


@pytest.mark.skipif(not shutil.which("gzip"), reason="gzip tool not installed")
def test_output_opens_with_standard_gzip_tool(tmp_path):
    _, gz, _ = roundtrip(SYNTHETIC, tmp_path, 6)
    subprocess.run(["gzip", "-t", str(gz)], check=True)
    assert subprocess.run(["gzip", "-dc", str(gz)], capture_output=True, check=True).stdout \
        == SYNTHETIC.read_bytes()


def test_output_is_reproducible(tmp_path):
    a = compress.compress(SYNTHETIC, tmp_path / "a.gz", 6)["output"]
    b = compress.compress(SYNTHETIC, tmp_path / "b.gz", 6)["output"]
    assert integrity.sha256_file(a) == integrity.sha256_file(b)


def test_refuses_to_overwrite_without_force(tmp_path):
    dst = tmp_path / "x.gz"
    dst.write_bytes(b"keep me")
    with pytest.raises(FileExistsError):
        compress.compress(SYNTHETIC, dst, 6)
    assert dst.read_bytes() == b"keep me"
    compress.compress(SYNTHETIC, dst, 6, force=True)
    assert dst.read_bytes() != b"keep me"


def test_refuses_source_as_destination(tmp_path):
    src = tmp_path / "s.fastq"
    src.write_bytes(SYNTHETIC.read_bytes())
    with pytest.raises(ValueError):
        compress.compress(src, src, 6, force=True)
    assert src.read_bytes() == SYNTHETIC.read_bytes()


def test_corrupt_gzip_fails_and_leaves_no_output(tmp_path):
    bad = tmp_path / "bad.gz"
    bad.write_bytes(b"not a gzip file")
    with pytest.raises(Exception):
        compress.restore(bad, tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_truncated_gzip_fails(tmp_path):
    _, gz, _ = roundtrip(SYNTHETIC, tmp_path, 6)
    gz.write_bytes(gz.read_bytes()[:-10])
    assert main(["restore", str(gz), "-o", str(tmp_path / "t.out")]) == 3


def test_invalid_level_rejected(tmp_path):
    with pytest.raises(ValueError):
        compress.compress(SYNTHETIC, tmp_path / "x.gz", 0)


def test_cli_compress_default_name_and_overwrite_exit_code(tmp_path, capsys):
    src = tmp_path / "s.fastq"
    src.write_bytes(SYNTHETIC.read_bytes())
    assert main(["compress", str(src), "--level", "1"]) == 0
    assert (tmp_path / "s.fastq.l1.gz").exists()
    assert main(["compress", str(src), "--level", "1"]) == 1  # exists, no --force
    assert main(["restore", str(tmp_path / "s.fastq.l1.gz")]) == 0
    assert (tmp_path / "s.fastq.l1.restored").read_bytes() == src.read_bytes()
