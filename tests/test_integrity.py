from genomix import integrity
from genomix.cli import main


def test_identical_files_match(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.write_bytes(b"ACGT" * 1000)
    b.write_bytes(b"ACGT" * 1000)
    assert integrity.verify(a, b)["match"]


def test_one_flipped_byte_is_detected(tmp_path):  # PV07
    a, b = tmp_path / "a", tmp_path / "b"
    data = bytearray(b"ACGT" * 1000)
    a.write_bytes(data)
    data[1234] ^= 0x01
    b.write_bytes(data)
    assert not integrity.verify(a, b)["match"]
    assert main(["verify", str(a), str(b)]) == 1


def test_known_sha256(tmp_path):
    f = tmp_path / "f"
    f.write_bytes(b"abc")
    assert integrity.sha256_file(f) == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


def test_log_appends(tmp_path):
    log = tmp_path / "integrity.jsonl"
    integrity.log({"op": "x"}, log)
    integrity.log({"op": "y"}, log)
    assert len(log.read_text().splitlines()) == 2


def test_missing_file_is_input_error(tmp_path):
    assert main(["verify", str(tmp_path / "nope"), str(tmp_path / "nope2")]) == 3
