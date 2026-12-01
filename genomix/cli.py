"""Command-line entry point: python -m genomix <command> ...

Exit codes: 0 ok, 1 operation failed (e.g. hash mismatch, transfer error),
2 usage error, 3 input error (missing/unreadable/invalid file).
"""
import argparse
import gzip
import json
import re
import sys
from pathlib import Path

from genomix import bench, compress, fastq, integrity, transfer

OK, FAILED, USAGE, BAD_INPUT = 0, 1, 2, 3
DATASET = bench.ROOT / "data" / "SRR020192.fastq"
DEFAULT_LOG = bench.ROOT / "results" / "integrity.jsonl"


def emit(result, out=None):
    text = json.dumps(result, indent=2)
    print(text)
    if out:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_text(text + "\n")


def cmd_analyze(args):
    emit(fastq.analyze(args.fastq), args.out)
    return OK


def cmd_compress(args):
    src = Path(args.src)
    dst = args.output or f"{src}.l{args.level}.gz"
    emit(compress.compress(src, dst, args.level, args.force))
    return OK


def cmd_restore(args):
    src = Path(args.src)
    dst = args.output or str(src.with_suffix("")) + ".restored"
    emit(compress.restore(src, dst, args.force))
    return OK


def cmd_verify(args):
    result = integrity.verify(args.reference, args.candidate)
    if args.log:
        integrity.log({"op": "verify", **result}, args.log)
    print(json.dumps(result, indent=2))
    if not result["match"]:
        print("INTEGRITY MISMATCH", file=sys.stderr)
        return FAILED
    return OK


def _endpoint(args):
    return transfer.Endpoint.from_env(
        host=args.host, port=args.port, user=args.user, identity=args.identity,
        known_hosts=args.known_hosts, remote_dir=args.remote_dir)


def cmd_send(args):
    try:
        record = transfer.send(args.file, _endpoint(args), args.remote_name, args.log)
    except transfer.TransferError as e:
        print(f"error: transfer failed, NOT marked as successful: {e}", file=sys.stderr)
        return FAILED
    print(json.dumps(record, indent=2))
    if not record["ok"]:
        print("INTEGRITY MISMATCH: received file differs from sent file", file=sys.stderr)
        return FAILED
    return OK


def cmd_bench(args):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", args.label):
        raise ValueError(f"invalid label {args.label!r}")
    run_dir, rows = bench.run(args.fastq, args.reps, tuple(args.levels), args.transfer, args.label)
    failed = [r for r in rows if not r["ok"]]
    print(f"{len(rows)} trials, {len(failed)} failed -> {run_dir}")
    print("next: python -m genomix report")
    return FAILED if failed else OK


def cmd_report(args):
    from genomix import report  # matplotlib is only loaded when charts are needed
    print(json.dumps(report.build(args.runs, args.out, args.primary), indent=2))
    return OK


def build_parser():
    p = argparse.ArgumentParser(prog="genomix", description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="command", required=True)

    a = sub.add_parser("analyze", help="validate a FASTQ file and compute quality metrics")
    a.add_argument("fastq")
    a.add_argument("--out", help="also write the metrics JSON to this file")
    a.set_defaults(func=cmd_analyze)

    c = sub.add_parser("compress", help="gzip a file at a given level (default output: <src>.l<level>.gz)")
    c.add_argument("src")
    c.add_argument("--level", type=int, default=6, choices=range(1, 10), metavar="1-9")
    c.add_argument("-o", "--output")
    c.add_argument("--force", action="store_true", help="overwrite an existing output file")
    c.set_defaults(func=cmd_compress)

    r = sub.add_parser("restore", help="decompress a gzip file (default output: <src without .gz>.restored)")
    r.add_argument("src")
    r.add_argument("-o", "--output")
    r.add_argument("--force", action="store_true", help="overwrite an existing output file")
    r.set_defaults(func=cmd_restore)

    v = sub.add_parser("verify", help="compare SHA-256 of two equivalent files")
    v.add_argument("reference")
    v.add_argument("candidate")
    v.add_argument("--log", help="append result to this JSONL integrity log")
    v.set_defaults(func=cmd_verify)

    s = sub.add_parser("send", help="upload a file over SFTP and verify its SHA-256 on the destination",
                       description="Settings: flag > GENOMIX_SFTP_<HOST|PORT|USER|IDENTITY|KNOWN_HOSTS|REMOTE_DIR>"
                                   " environment variable > local test container (127.0.0.1:2222).")
    s.add_argument("file")
    s.add_argument("--host")
    s.add_argument("--port", type=int)
    s.add_argument("--user")
    s.add_argument("--identity", help="private key file (never committed)")
    s.add_argument("--known-hosts", help="file with the pinned host key")
    s.add_argument("--remote-dir")
    s.add_argument("--remote-name", help="default: <UTC timestamp>-<random>-<file name>")
    s.add_argument("--log", default=str(DEFAULT_LOG), help="integrity log (default: %(default)s)")
    s.set_defaults(func=cmd_send)

    b = sub.add_parser("bench", help="repeat every stage in fresh processes and write CSV measurements")
    b.add_argument("fastq", nargs="?", default=str(DATASET), help="default: %(default)s")
    b.add_argument("--reps", type=int, default=5, help="repetitions per stage (>= 3 required by the brief)")
    b.add_argument("--levels", type=int, nargs="+", default=[1, 6], choices=range(1, 10), metavar="L")
    b.add_argument("--transfer", type=int, metavar="L",
                   help="also measure SFTP transfer of the level-L gzip (needs the SFTP endpoint)")
    b.add_argument("--label", default="local",
                   help="environment tag, e.g. loopback or lan (letters, digits, - and _)")
    b.set_defaults(func=cmd_bench)

    rp = sub.add_parser("report", help="rebuild tables and charts from results/runs/*/trials.csv")
    rp.add_argument("--runs", default=str(bench.ROOT / "results" / "runs"))
    rp.add_argument("--out", default=str(bench.ROOT / "results"))
    rp.add_argument("--primary", help="label used for the compression chart (default: first label)")
    rp.set_defaults(func=cmd_report)
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except FileExistsError as e:
        print(f"error: {e.strerror}: {e.filename}", file=sys.stderr)
        return FAILED
    except (FileNotFoundError, PermissionError, IsADirectoryError) as e:
        print(f"error: {e.strerror}: {e.filename}", file=sys.stderr)
        return BAD_INPUT
    except (fastq.FastqError, gzip.BadGzipFile, EOFError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return BAD_INPUT
