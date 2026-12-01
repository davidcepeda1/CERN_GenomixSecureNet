"""SFTP upload with host-key verification and a SHA-256 check at the destination (RF05).

Uses the system OpenSSH client (`sftp`, `ssh`), never a password:
- BatchMode=yes             -> fail instead of prompting for anything
- StrictHostKeyChecking=yes -> refuse unknown or changed host keys
- UserKnownHostsFile=<file> -> the project's pinned host key, not ~/.ssh
- IdentitiesOnly=yes        -> use only the given key

The received file's SHA-256 is computed ON THE DESTINATION (`ssh ... sha256sum`)
and compared with the hash of the file that was sent. A transfer counts as
correct only if the upload succeeded AND both hashes match; every attempt,
successful or not, is appended to the integrity log.
"""
import os
import re
import secrets
import shlex
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from genomix import integrity

ROOT = Path(__file__).resolve().parents[1]
SAFE_NAME = re.compile(r"^[A-Za-z0-9._-]+$")
SAFE_DIR = re.compile(r"^[A-Za-z0-9._/-]+$")


class TransferError(RuntimeError):
    """The SFTP/SSH step failed (connection, authentication, host key, timeout)."""


@dataclass
class Endpoint:
    host: str = "127.0.0.1"
    port: int = 2222
    user: str = "genomix"
    identity: Path = ROOT / "docker" / "keys" / "id_ed25519"
    known_hosts: Path = ROOT / "docker" / "known_hosts"
    remote_dir: str = "upload"
    timeout: int = 10  # seconds to establish the connection

    @classmethod
    def from_env(cls, **overrides):
        """Explicit override > GENOMIX_SFTP_* environment variable > default (local test container)."""
        d, env = cls(), os.environ.get
        pick = lambda key: overrides.get(key) or env(f"GENOMIX_SFTP_{key.upper()}", getattr(d, key))
        return cls(host=pick("host"), port=int(pick("port")), user=pick("user"),
                   identity=Path(pick("identity")), known_hosts=Path(pick("known_hosts")),
                   remote_dir=pick("remote_dir"))

    def target(self):
        return f"{self.user}@{self.host}"

    def ssh_options(self):
        return [
            "-o", "BatchMode=yes",
            "-o", "StrictHostKeyChecking=yes",
            "-o", f"UserKnownHostsFile={self.known_hosts}",
            "-o", "IdentitiesOnly=yes",
            "-o", f"ConnectTimeout={self.timeout}",
            "-i", str(self.identity),
        ]


def _run(cmd, stdin=None, timeout=600):
    try:
        p = subprocess.run(cmd, input=stdin, capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError:
        raise TransferError(f"'{cmd[0]}' is not installed") from None
    except subprocess.TimeoutExpired:
        raise TransferError(f"'{cmd[0]}' timed out after {timeout}s") from None
    if p.returncode != 0:
        tail = " | ".join(line for line in p.stderr.strip().splitlines()[-3:] if line.strip("@ "))
        raise TransferError(f"{cmd[0]} failed (exit {p.returncode}): {tail or 'no error output'}")
    return p.stdout


def upload(local, remote_path, ep):
    """Upload one file with `sftp -b` (batch mode aborts on the first error)."""
    _run(["sftp", *ep.ssh_options(), "-P", str(ep.port), "-b", "-", ep.target()],
         stdin=f'put "{local}" "{remote_path}"\n')


def handshake(ep):
    """Open and close one SSH session (key exchange, host-key check, auth), no data.

    Measures the fixed per-connection cost that `send` pays twice
    (once for sftp, once for the remote sha256sum).
    """
    _run(["ssh", *ep.ssh_options(), "-p", str(ep.port), ep.target(), "true"])


def remote_sha256(remote_path, ep):
    out = _run(["ssh", *ep.ssh_options(), "-p", str(ep.port), ep.target(),
                f"sha256sum -- {shlex.quote(remote_path)}"])
    digest = out.split()[0] if out.split() else ""
    if not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise TransferError(f"unexpected sha256sum output from destination: {out.strip()!r}")
    return digest


def send(local, ep=None, remote_name=None, log_path=None):
    """Upload `local`, verify its SHA-256 on the destination, log the attempt.

    Returns the log record (record["ok"] is True only if the hashes match).
    Raises TransferError if the upload or the remote hash step fails (also logged).
    """
    ep = ep or Endpoint()
    local = Path(local)
    if not local.is_file():
        raise FileNotFoundError(2, "No such file", str(local))
    for f in (ep.identity, ep.known_hosts):
        if not Path(f).is_file():
            raise FileNotFoundError(2, "missing SSH file (run ./scripts/setup_sftp.sh)", str(f))
    if any(c in str(local) for c in '"\n'):
        raise ValueError("local path must not contain double quotes or newlines")
    if not SAFE_DIR.match(ep.remote_dir):
        raise ValueError(f"unsafe remote directory: {ep.remote_dir!r}")
    # A unique name per attempt: repeated runs never collide with (read-only) earlier uploads.
    name = remote_name or f"{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}-{secrets.token_hex(3)}-{local.name}"
    if not SAFE_NAME.match(name):
        raise ValueError(f"unsafe remote file name: {name!r}")
    remote_path = f"{ep.remote_dir}/{name}"

    size = local.stat().st_size
    record = {
        "op": "send",
        "protocol": "SFTP/SSH",
        "local": str(local),
        "remote": f"{ep.target()}:{ep.port}:{remote_path}",
        "bytes": size,
        "sha256_sent": integrity.sha256_file(local),
    }
    try:
        t0 = time.perf_counter()
        upload(local, remote_path, ep)
        seconds = time.perf_counter() - t0
        received = remote_sha256(remote_path, ep)
    except TransferError as e:
        record.update(ok=False, error=str(e))
        if log_path:
            integrity.log(record, log_path)
        raise

    match = received == record["sha256_sent"]
    record.update(
        sha256_received=received,
        match=match,
        ok=match,
        seconds=seconds,  # sftp process wall time, includes the SSH handshake
        mb_per_s=size / seconds / 1e6 if seconds > 0 else None,  # MB = 10^6 bytes
    )
    if log_path:
        integrity.log(record, log_path)
    return record
