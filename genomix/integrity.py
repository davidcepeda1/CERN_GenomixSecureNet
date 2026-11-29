"""SHA-256 fingerprints and an append-only integrity log (RF04).

A hash detects change against a trusted reference. It does not encrypt,
authenticate the sender, or provide privacy -- SSH/SFTP covers transport.
"""
import hashlib
import json
import time
from pathlib import Path

CHUNK = 1 << 20  # 1 MiB: streaming, constant memory


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while block := f.read(CHUNK):
            h.update(block)
    return h.hexdigest()


def verify(reference, candidate):
    """Compare two files of the SAME representation (fastq vs fastq, gz vs gz)."""
    ref, cand = sha256_file(reference), sha256_file(candidate)
    return {
        "reference": str(reference),
        "candidate": str(candidate),
        "sha256_reference": ref,
        "sha256_candidate": cand,
        "match": ref == cand,
    }


def log(record, log_path):
    """Append one JSON line with a UTC timestamp; never rewrites earlier entries."""
    Path(log_path).parent.mkdir(parents=True, exist_ok=True)
    entry = {"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **record}
    with open(log_path, "a") as f:
        f.write(json.dumps(entry) + "\n")
    return entry
