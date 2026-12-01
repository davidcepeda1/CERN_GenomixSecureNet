"""Repeated, separately measured pipeline stages (RF06).

Every trial runs in a FRESH Python process, so each stage gets its own memory
peak and no trial inherits caches/objects from the previous one.

Instruments (declared, Context.md §7):
- wall time   : time.perf_counter() around the operation only (monotonic;
                interpreter start-up excluded)
- CPU time    : time.process_time() of the trial process (user + sys).
                cpu_util = cpu_seconds / seconds: ~1 means CPU-bound, << 1
                means the process was waiting (disk or network)
- memory      : peak resident set size (VmHWM in /proc/self/status) of the
                trial process, read by the process itself at the end. VmHWM
                belongs to the address space created at exec, so it does NOT
                inherit the parent's peak (getrusage ru_maxrss does on Linux).
                It includes the Python interpreter: the `baseline` stage
                measures that floor so it can be subtracted
- units       : MB = 10^6 bytes (decimal), MB/s = throughput bytes / seconds

Stages and their throughput bytes:
- baseline  : no work (interpreter + imports floor)        -> -
- disk_copy : copy FASTQ + fsync (disk reference)          -> FASTQ bytes
- analyze   : fastq.analyze                                -> FASTQ bytes
- compress  : gzip at level L                              -> FASTQ bytes (uncompressed side)
- restore   : gunzip                                       -> FASTQ bytes (uncompressed side)
- verify    : SHA-256 of original and restored, compare    -> 2 x FASTQ bytes
- ssh_handshake : one SSH connect + host-key check + auth, no data -> -
                (fixed per-connection cost; `transfer` pays it twice)
- transfer  : local SHA-256 + SFTP upload + remote SHA-256  -> gzip bytes sent
                (the upload-only time is also in integrity.jsonl, "seconds")

Inputs are read through the OS page cache (warm after the first trial);
only disk_copy forces data to the device (fsync). Linux/WSL only (/proc).
"""
import csv
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COLUMNS = ["run_id", "label", "rep", "stage", "level", "bytes_in", "bytes_out", "seconds",
           "cpu_seconds", "cpu_util", "mb_per_s", "peak_rss_mb", "ok", "error"]


# ---------- child side: one stage, measured --------------------------------

def _do(stage, s):
    from genomix import compress, fastq, integrity

    src = Path(s["fastq"])
    size = src.stat().st_size
    if stage == "baseline":
        return 0, 0, None, True
    if stage == "disk_copy":
        with open(src, "rb") as fin, open(s["copy"], "wb") as fout:
            while block := fin.read(1 << 20):
                fout.write(block)
            fout.flush()
            os.fsync(fout.fileno())
        return size, size, size, True
    if stage == "analyze":
        fastq.analyze(src)
        return size, 0, size, True
    if stage == "compress":
        r = compress.compress(src, s["gz"], s["level"], force=True)
        return size, r["bytes_out"], size, True
    if stage == "restore":
        compress.restore(s["gz"], s["restored"], force=True)
        return Path(s["gz"]).stat().st_size, size, size, True
    if stage == "verify":
        r = integrity.verify(src, s["restored"])
        integrity.log({"op": "verify", "run_id": s["run_id"], "rep": s["rep"], "level": s["level"], **r},
                      s["log"])
        return 2 * size, 0, 2 * size, r["match"]
    if stage == "ssh_handshake":
        from genomix import transfer
        transfer.handshake(transfer.Endpoint.from_env())
        return 0, 0, None, True
    if stage == "transfer":
        from genomix import transfer  # only needed (and only available) with SFTP set up
        r = transfer.send(s["gz"], transfer.Endpoint.from_env(), log_path=s["log"])
        return r["bytes"], r["bytes"], r["bytes"], r["ok"]
    raise ValueError(f"unknown stage {stage!r}")


def _peak_rss_mb():
    for line in open("/proc/self/status"):
        if line.startswith("VmHWM:"):
            return int(line.split()[1]) * 1024 / 1e6  # kB -> MB (10^6 bytes)
    return None


def _child(spec):
    # Import before starting the clock: module loading is not part of any stage.
    import genomix.compress, genomix.fastq, genomix.integrity  # noqa: E401,F401
    if spec["stage"] in ("ssh_handshake", "transfer"):
        try:
            import genomix.transfer  # noqa: F401
        except ImportError:
            pass  # reported as a failed trial by _do
    t0, c0 = time.perf_counter(), time.process_time()
    try:
        bytes_in, bytes_out, tput, ok = _do(spec["stage"], spec)
        error = ""
    except Exception as e:  # report every failure as a measured, NOT ok trial
        bytes_in = bytes_out = tput = None
        ok, error = False, f"{type(e).__name__}: {e}"
    seconds, cpu = time.perf_counter() - t0, time.process_time() - c0
    print(json.dumps({"bytes_in": bytes_in, "bytes_out": bytes_out, "tput": tput,
                      "seconds": seconds, "cpu_seconds": cpu, "peak_rss_mb": _peak_rss_mb(),
                      "ok": ok, "error": error}))
    return 0 if ok else 1


# ---------- parent side: schedule trials, collect rows ---------------------

def _trial(spec):
    out = subprocess.run([sys.executable, "-m", "genomix.bench", "--trial", json.dumps(spec)],
                         cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).stdout
    try:
        r = json.loads(out.strip().splitlines()[-1])
    except (IndexError, json.JSONDecodeError):
        r = {"bytes_in": None, "bytes_out": None, "tput": None, "seconds": None,
             "cpu_seconds": None, "peak_rss_mb": None, "ok": False,
             "error": f"trial crashed: {out.strip()[-300:]}"}
    s, cpu = r["seconds"], r["cpu_seconds"]
    return {
        "bytes_in": r["bytes_in"], "bytes_out": r["bytes_out"], "seconds": s, "cpu_seconds": cpu,
        "cpu_util": cpu / s if s and cpu is not None else None,
        "mb_per_s": r["tput"] / s / 1e6 if r["tput"] and s else None,
        "peak_rss_mb": r["peak_rss_mb"],
        "ok": r["ok"], "error": r["error"],
    }


def _cmd(*args):
    """First output line of a successful command, else None (never an error message)."""
    try:
        p = subprocess.run(args, capture_output=True, text=True, cwd=ROOT)
    except FileNotFoundError:
        return None
    text = (p.stdout or p.stderr).strip()  # `ssh -V` prints to stderr
    return text.splitlines()[0] if p.returncode == 0 and text else None


def _rel(path):
    """Paths inside the project are stored relative to it: logs and results are
    published, and must not leak the local user name or home directory."""
    p = Path(path).resolve()
    return p.relative_to(ROOT) if p.is_relative_to(ROOT) else p


def environment(label, fastq_path):
    import zlib

    import psutil

    cpu = platform.processor()
    try:
        cpu = next(l.split(":", 1)[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name"))
    except (OSError, StopIteration):
        pass
    commit = _cmd("git", "rev-parse", "HEAD")
    dirty = bool(_cmd("git", "status", "--porcelain", "--untracked-files=no"))
    return {
        "label": label,
        "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "platform": platform.platform(),
        "python": platform.python_version(),
        "cpu_model": cpu,
        "logical_cpus": os.cpu_count(),
        "ram_bytes": psutil.virtual_memory().total,
        "zlib": zlib.ZLIB_RUNTIME_VERSION,
        "openssh": _cmd("ssh", "-V"),
        "git_commit": f"{commit}{'-dirty' if dirty else ''}" if commit else None,
        "input": {"path": str(fastq_path), "bytes": (ROOT / fastq_path).stat().st_size},
        "instruments": {
            "wall_time": "time.perf_counter (monotonic), operation only",
            "cpu_time": "time.process_time (user+sys) of the trial process",
            "memory": "peak RSS (VmHWM) of a fresh trial process, self-reported; includes interpreter, see 'baseline'",
            "units": "MB = 10^6 bytes",
        },
        "conditions": "inputs read through a warm OS page cache; only disk_copy forces fsync",
    }


def run(fastq_path, reps=5, levels=(1, 6), transfer_level=None, label="local",
        out_root=ROOT / "results" / "runs", workdir=ROOT / "data" / "bench",
        log=ROOT / "results" / "integrity.jsonl", progress=print):
    """Run all trials and write <out_root>/<run_id>/{trials.csv,environment.json}. Returns (run dir, rows)."""
    if reps < 1:
        raise ValueError("reps must be >= 1")
    if transfer_level is not None and transfer_level not in levels:
        raise ValueError("transfer level must be one of the compressed levels")
    fastq_path = _rel(fastq_path)
    if not (ROOT / fastq_path).is_file():
        raise FileNotFoundError(2, "No such file", str(fastq_path))
    run_id = f"{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}-{label}"
    run_dir = Path(out_root) / run_id
    run_dir.mkdir(parents=True)
    workdir, log = _rel(workdir), _rel(log)
    (ROOT / workdir).mkdir(parents=True, exist_ok=True)
    (run_dir / "environment.json").write_text(json.dumps(environment(label, fastq_path), indent=2) + "\n")

    base = {"fastq": str(fastq_path), "run_id": run_id, "log": str(log),
            "copy": str(workdir / "copy.fastq")}
    rows = []
    with open(run_dir / "trials.csv", "w", newline="") as f:
        w = csv.DictWriter(f, COLUMNS)
        w.writeheader()

        def measure(rep, stage, level=None, **extra):
            spec = {**base, **extra, "stage": stage, "rep": rep, "level": level}
            row = {"run_id": run_id, "label": label, "rep": rep, "stage": stage, "level": level,
                   **_trial(spec)}
            w.writerow(row)
            f.flush()  # keep completed trials even if a later one hangs
            rows.append(row)
            status = "ok" if row["ok"] else f"FAILED {row['error']}"
            progress(f"rep {rep} {stage:<9} {'' if level is None else f'L{level}':<3} "
                     f"{row['seconds'] or 0:8.4f} s  {status}")

        for rep in range(1, reps + 1):  # interleave stages within a rep so drift hits all equally
            measure(rep, "baseline")
            measure(rep, "disk_copy")
            measure(rep, "analyze")
            for level in levels:
                files = {"gz": str(workdir / f"bench.l{level}.gz"),
                         "restored": str(workdir / f"bench.l{level}.fastq")}
                measure(rep, "compress", level, **files)
                measure(rep, "restore", level, **files)
                measure(rep, "verify", level, **files)
                if level == transfer_level:
                    measure(rep, "ssh_handshake")
                    measure(rep, "transfer", level, **files)
    return run_dir, rows


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--trial":
        raise SystemExit(_child(json.loads(sys.argv[2])))
    raise SystemExit("internal entry point; use: python -m genomix bench")
