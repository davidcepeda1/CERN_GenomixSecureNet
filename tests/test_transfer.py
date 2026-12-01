import json
import socket
import subprocess

import pytest

from genomix import transfer
from genomix.cli import main

LOCAL = transfer.Endpoint()  # the docker test container from scripts/setup_sftp.sh


def _container_up():
    if not (LOCAL.identity.is_file() and LOCAL.known_hosts.is_file()):
        return False
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex((LOCAL.host, LOCAL.port)) == 0


needs_container = pytest.mark.skipif(not _container_up(), reason="run ./scripts/setup_sftp.sh first")


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]  # closed again on exit: nothing listens there


@pytest.fixture
def payload(tmp_path):
    p = tmp_path / "payload.fastq.gz"
    p.write_bytes(b"\x1f\x8b" + bytes(range(256)) * 64)
    return p


@pytest.fixture
def dummy_ep(tmp_path):
    """Endpoint with placeholder key files, pointing at a port where nothing listens."""
    (tmp_path / "id").write_text("not a real key\n")
    (tmp_path / "kh").write_text("")
    return transfer.Endpoint(port=_free_port(), identity=tmp_path / "id",
                             known_hosts=tmp_path / "kh", timeout=3)


def _log_lines(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


# PV08: connection failure is a controlled error and is logged as NOT ok
def test_connection_refused_raises_and_logs_failure(payload, dummy_ep, tmp_path):
    log = tmp_path / "integrity.jsonl"
    with pytest.raises(transfer.TransferError, match="sftp failed"):
        transfer.send(payload, dummy_ep, log_path=log)
    [entry] = _log_lines(log)
    assert entry["ok"] is False and "error" in entry and "sha256_received" not in entry


def test_cli_connection_refused_exits_1(payload, dummy_ep, tmp_path, capsys):
    log = tmp_path / "integrity.jsonl"
    code = main(["send", str(payload), "--port", str(dummy_ep.port),
                 "--identity", str(dummy_ep.identity), "--known-hosts", str(dummy_ep.known_hosts),
                 "--log", str(log)])
    out, err = capsys.readouterr()
    assert code == 1
    assert out == "" and "NOT marked as successful" in err
    assert _log_lines(log)[0]["ok"] is False


# PV07 applied to transfer: destination hash differs -> mismatch, exit 1
def test_hash_mismatch_is_reported_as_failure(payload, dummy_ep, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(transfer, "upload", lambda *a: None)
    monkeypatch.setattr(transfer, "remote_sha256", lambda *a: "0" * 64)
    log = tmp_path / "integrity.jsonl"
    record = transfer.send(payload, dummy_ep, log_path=log)
    assert (record["match"], record["ok"]) == (False, False)
    assert _log_lines(log)[0]["match"] is False

    code = main(["send", str(payload), "--identity", str(dummy_ep.identity),
                 "--known-hosts", str(dummy_ep.known_hosts), "--log", str(log)])
    assert code == 1 and "INTEGRITY MISMATCH" in capsys.readouterr().err


def test_missing_key_files_are_input_errors(payload, tmp_path):
    ep = transfer.Endpoint(identity=tmp_path / "nope", known_hosts=tmp_path / "nope2")
    with pytest.raises(FileNotFoundError, match="setup_sftp"):
        transfer.send(payload, ep)


@pytest.mark.parametrize("name", ["../escape", "a b", "x;rm -rf ~", "quo'te"])
def test_unsafe_remote_names_are_rejected(payload, dummy_ep, name):
    with pytest.raises(ValueError):
        transfer.send(payload, dummy_ep, remote_name=name)


# PV06: real SFTP session against the test container
@needs_container
def test_real_send_matches_hash_on_destination(payload, tmp_path):
    log = tmp_path / "integrity.jsonl"
    record = transfer.send(payload, log_path=log)
    assert record["ok"] and record["sha256_received"] == record["sha256_sent"]
    assert record["bytes"] == payload.stat().st_size and record["seconds"] > 0
    assert _log_lines(log)[0]["ok"] is True


@needs_container
def test_repeated_sends_do_not_collide(payload):
    a, b = transfer.send(payload), transfer.send(payload)
    assert a["remote"] != b["remote"] and a["ok"] and b["ok"]


@needs_container
def test_forged_host_key_is_rejected(payload, tmp_path):
    subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(tmp_path / "fake")], check=True)
    fake_pub = " ".join((tmp_path / "fake.pub").read_text().split()[:2])
    (tmp_path / "kh").write_text(f"[{LOCAL.host}]:{LOCAL.port} {fake_pub}\n")
    ep = transfer.Endpoint(known_hosts=tmp_path / "kh")
    with pytest.raises(transfer.TransferError):
        transfer.send(payload, ep)
