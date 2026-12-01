import csv
import json
import socket

import pytest

from conftest import SYNTHETIC
from genomix import bench, report
from genomix.cli import main


@pytest.fixture(scope="module")
def measured(tmp_path_factory):
    """One real benchmark run on the synthetic file: 3 reps x levels 1 and 6."""
    root = tmp_path_factory.mktemp("bench")
    run_dir, rows = bench.run(SYNTHETIC, reps=3, levels=(1, 6), label="test",
                              out_root=root / "runs", workdir=root / "work",
                              log=root / "integrity.jsonl", progress=lambda *_: None)
    return root, run_dir, rows


def test_every_stage_measured_three_times(measured):
    _, run_dir, rows = measured
    stages = [(r["stage"], r["level"]) for r in rows]
    for key in [("baseline", None), ("disk_copy", None), ("analyze", None),
                ("compress", 1), ("restore", 1), ("verify", 1),
                ("compress", 6), ("restore", 6), ("verify", 6)]:
        assert stages.count(key) == 3, key
    assert all(r["ok"] for r in rows)
    assert all(r["seconds"] >= 0 and r["peak_rss_mb"] > 0 for r in rows)


def test_measurement_files_are_complete(measured):
    _, run_dir, rows = measured
    with open(run_dir / "trials.csv", newline="") as f:
        saved = list(csv.DictReader(f))
    assert len(saved) == len(rows) and list(saved[0]) == bench.COLUMNS
    env = json.loads((run_dir / "environment.json").read_text())
    for key in ("platform", "python", "cpu_model", "ram_bytes", "instruments", "input"):
        assert env[key]


def test_verify_results_go_to_integrity_log(measured):
    root, _, _ = measured
    entries = [json.loads(line) for line in (root / "integrity.jsonl").read_text().splitlines()]
    assert len(entries) == 6 and all(e["op"] == "verify" and e["match"] for e in entries)


def test_failed_transfer_is_recorded_not_hidden(tmp_path, monkeypatch):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        closed_port = s.getsockname()[1]
    monkeypatch.setenv("GENOMIX_SFTP_PORT", str(closed_port))  # inherited by trial processes
    _, rows = bench.run(SYNTHETIC, reps=1, levels=(6,), transfer_level=6, label="t",
                        out_root=tmp_path / "runs", workdir=tmp_path / "w",
                        log=tmp_path / "log.jsonl", progress=lambda *_: None)
    network = [r for r in rows if r["stage"] in ("ssh_handshake", "transfer")]
    assert [r["stage"] for r in network] == ["ssh_handshake", "transfer"]
    assert all(r["ok"] is False and r["error"] for r in network)
    assert all(r["ok"] for r in rows if r not in network)  # other stages unaffected


# PV09: results are rebuilt from the measurement files, byte for byte
def test_report_is_reproducible_from_measurements(measured):
    root, _, _ = measured
    out = root / "report"
    first = report.build(root / "runs", out)
    files = [out / "summary.csv", out / "summary.md", *map(type(out), first["figures"])]
    assert len(first["figures"]) == 2
    before = {p: p.read_bytes() for p in files}
    for p in files:
        p.unlink()
    report.build(root / "runs", out)
    assert {p: p.read_bytes() for p in files} == before


def test_summary_statistics(tmp_path):
    run = tmp_path / "runs" / "r1"
    run.mkdir(parents=True)
    rows = [{"run_id": "r1", "label": "x", "rep": i, "stage": "compress", "level": 6,
             "bytes_in": 1000, "bytes_out": 250, "seconds": s, "cpu_seconds": s, "cpu_util": 1.0,
             "mb_per_s": 1000 / s / 1e6, "peak_rss_mb": 20 + i, "ok": True, "error": ""}
            for i, s in enumerate([1.0, 2.0, 3.0], 1)]
    rows.append({**rows[0], "rep": 4, "seconds": 99.0, "ok": False, "error": "boom"})
    with open(run / "trials.csv", "w", newline="") as f:
        w = csv.DictWriter(f, bench.COLUMNS)
        w.writeheader()
        w.writerows(rows)
    [s] = report.summarize(report.load(tmp_path / "runs")[0])
    assert (s["n"], s["n_ok"]) == (4, 3)            # failure counted, excluded from stats
    assert s["seconds_mean"] == 2.0 and s["seconds_sd"] == 1.0
    assert (s["seconds_min"], s["seconds_max"]) == (1.0, 3.0)
    assert s["ratio"] == 0.25 and s["peak_rss_mb_max"] == 23


def test_report_without_measurements_is_input_error(tmp_path):
    assert main(["report", "--runs", str(tmp_path / "none"), "--out", str(tmp_path)]) == 3


def test_bench_rejects_bad_label():
    assert main(["bench", str(SYNTHETIC), "--label", "../x"]) == 3
