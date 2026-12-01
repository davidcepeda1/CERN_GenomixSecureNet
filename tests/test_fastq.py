import json

import pytest

from conftest import DATASET, SYNTHETIC, needs_dataset
from genomix.cli import main
from genomix.fastq import FastqError, analyze


# PV02: hand-checkable synthetic file
# reads GGCA + CCGT -> 8 bases, G+C = 6 -> 75 %; quality '5' -> 53 - 33 = 20
def test_synthetic_file_gives_known_metrics():
    m = analyze(SYNTHETIC)
    assert m["reads"] == 2
    assert m["bases"] == 8
    assert m["gc_percent"] == 75.0
    assert m["mean_phred"] == 20.0
    assert (m["min_length"], m["max_length"], m["mean_length"]) == (4, 4, 4.0)
    assert m["ambiguous_bases"] == 0


def test_ambiguous_bases_excluded_from_gc_but_counted(write_fastq):
    # G C N N : GC over unambiguous = 2/2 = 100 %; mean Q = (40+40+0+0)/4 = 20
    m = analyze(write_fastq("@r\nGCNN\n+\nII!!\n"))
    assert m["gc_percent"] == 100.0
    assert m["ambiguous_bases"] == 2
    assert m["mean_phred"] == 20.0


def test_all_ambiguous_gives_no_gc_instead_of_division_error(write_fastq):
    assert analyze(write_fastq("@r\nNNNN\n+\n!!!!\n"))["gc_percent"] is None


def test_lowercase_and_crlf_are_accepted(write_fastq):
    m = analyze(write_fastq("@r\r\nggca\r\n+\r\n5555\r\n"))
    assert (m["reads"], m["gc_percent"]) == (1, 75.0)


# PV03: incomplete record
@pytest.mark.parametrize("text, line", [
    ("@r1\nACGT\n+\nIIII\n@r2\nACGT\n", 5),   # truncated second record
    ("@r1\nACGT\n", 1),                       # truncated single record
])
def test_incomplete_record_is_reported_with_line(write_fastq, text, line):
    with pytest.raises(FastqError, match="incomplete record") as e:
        analyze(write_fastq(text))
    assert e.value.line == line


# PV04: sequence/quality length mismatch
def test_length_mismatch_is_reported(write_fastq):
    with pytest.raises(FastqError, match="sequence length 4 != quality length 3"):
        analyze(write_fastq("@r\nACGT\n+\nIII\n"))


@pytest.mark.parametrize("text, msg", [
    ("", "empty file"),
    ("r\nACGT\n+\nIIII\n", "must start with '@'"),
    ("@r\nACGT\n-\nIIII\n", "must start with '\\+'"),
    ("@r\nAC#T\n+\nIIII\n", "invalid sequence character"),
    ("@r\nACGT\n+\nII I\n", "outside Phred\\+33"),
    ("@r\n\n+\n\n", "empty sequence"),
])
def test_malformed_input_is_rejected(write_fastq, text, msg):
    with pytest.raises(FastqError, match=msg):
        analyze(write_fastq(text))


def test_cli_bad_input_exits_3_and_prints_no_metrics(write_fastq, capsys):
    assert main(["analyze", str(write_fastq("@r\nACGT\n+\nIII\n"))]) == 3
    out, err = capsys.readouterr()
    assert out == ""  # no misleading partial metrics on stdout
    assert "quality length" in err


def test_cli_missing_file_and_directory_exit_3(tmp_path):
    assert main(["analyze", str(tmp_path / "missing.fastq")]) == 3
    assert main(["analyze", str(tmp_path)]) == 3


def test_cli_writes_metrics_json(tmp_path, capsys):
    out = tmp_path / "m.json"
    assert main(["analyze", str(SYNTHETIC), "--out", str(out)]) == 0
    assert json.loads(out.read_text())["reads"] == 2


# PV01: public dataset vs ENA metadata and Biopython
@needs_dataset
def test_srr020192_matches_ena_and_biopython():
    from Bio.SeqIO.QualityIO import FastqGeneralIterator

    m = analyze(DATASET)
    assert m["reads"] == 41892          # ENA read_count + Biopython tutorial
    # Bases in the FASTQ, cross-checked with Biopython (below) and awk.
    # ENA's base_count (8 645 461) is higher: it describes the original 454 SRA
    # run; this FASTQ holds only the biological read of each spot (headers "/2").
    assert m["bases"] == 7791533

    with open(DATASET) as f:
        bio = [(len(s), q) for _, s, q in FastqGeneralIterator(f)]
    assert len(bio) == m["reads"]
    assert sum(n for n, _ in bio) == m["bases"]
    bio_q = sum(ord(c) - 33 for _, q in bio for c in q) / m["bases"]
    assert m["mean_phred"] == pytest.approx(bio_q)
