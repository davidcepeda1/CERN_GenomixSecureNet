"""Command-line entry point: python -m genomix <command> ...

Exit codes: 0 ok, 1 operation failed (e.g. hash mismatch, transfer error),
2 usage error, 3 input error (missing/unreadable/invalid file).
"""
import argparse
import json
import sys

from genomix import integrity, transfer

OK, FAILED, USAGE, BAD_INPUT = 0, 1, 2, 3
DEFAULT_LOG = transfer.ROOT / "results" / "integrity.jsonl"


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


def cmd_verify(args):
    result = integrity.verify(args.reference, args.candidate)
    if args.log:
        integrity.log({"op": "verify", **result}, args.log)
    print(json.dumps(result, indent=2))
    if not result["match"]:
        print("INTEGRITY MISMATCH", file=sys.stderr)
        return FAILED
    return OK


def not_implemented(args):
    print(f"error: '{args.command}' not implemented yet", file=sys.stderr)
    return USAGE


def build_parser():
    p = argparse.ArgumentParser(prog="genomix", description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="command", required=True)

    v = sub.add_parser("verify", help="compare SHA-256 of two equivalent files")
    v.add_argument("reference")
    v.add_argument("candidate")
    v.add_argument("--log", help="append result to this JSONL integrity log")
    v.set_defaults(func=cmd_verify)

    for name, help_ in [
        ("analyze", "validate a FASTQ file and compute quality metrics"),
        ("compress", "gzip a FASTQ file at a given level"),
        ("restore", "decompress a gzip file"),
        ("bench", "repeat timed runs and write CSV measurements"),
        ("report", "build tables and charts from CSV measurements"),
    ]:
        sub.add_parser(name, help=help_).set_defaults(func=not_implemented)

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
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (FileNotFoundError, PermissionError, IsADirectoryError) as e:
        print(f"error: {e.strerror}: {e.filename}", file=sys.stderr)
        return BAD_INPUT
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return BAD_INPUT
