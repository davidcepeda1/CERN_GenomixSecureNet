"""Command-line entry point: python -m genomix <command> ...

Exit codes: 0 ok, 1 operation failed (e.g. hash mismatch, transfer error),
2 usage error, 3 input error (missing/unreadable/invalid file).
"""
import argparse
import json
import sys

from genomix import integrity

OK, FAILED, USAGE, BAD_INPUT = 0, 1, 2, 3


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
        ("send", "upload a file over SFTP and verify it"),
        ("bench", "repeat timed runs and write CSV measurements"),
        ("report", "build tables and charts from CSV measurements"),
    ]:
        sub.add_parser(name, help=help_).set_defaults(func=not_implemented)
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (FileNotFoundError, PermissionError, IsADirectoryError) as e:
        print(f"error: {e.strerror}: {e.filename}", file=sys.stderr)
        return BAD_INPUT
