"""Lossless gzip compression and restoration (RF03).

Output is standard gzip (RFC 1952): `gzip -d` / `zcat` can open it.
mtime=0 in the gzip header makes the output byte-reproducible for the same
input and level; it does not change the restored content.
Existing files are never overwritten unless force=True.
"""
import gzip
import shutil
from pathlib import Path

CHUNK = 1 << 20  # 1 MiB streaming buffer


def _check_target(dst, force):
    dst = Path(dst)
    if dst.exists() and not force:
        raise FileExistsError(17, "refusing to overwrite existing file (use --force)", str(dst))
    return dst


def compress(src, dst, level=6, force=False):
    if not 1 <= level <= 9:
        raise ValueError(f"gzip level must be 1..9, got {level}")
    src, dst = Path(src), _check_target(dst, force)
    if src.resolve() == dst.resolve():
        raise ValueError("source and destination are the same file")
    with open(src, "rb") as fin, open(dst, "wb") as raw, \
            gzip.GzipFile(filename=src.name, mode="wb", compresslevel=level, fileobj=raw, mtime=0) as fout:
        shutil.copyfileobj(fin, fout, CHUNK)
    return _sizes(src, dst, level)


def restore(src, dst, force=False):
    src, dst = Path(src), _check_target(dst, force)
    if src.resolve() == dst.resolve():
        raise ValueError("source and destination are the same file")
    try:
        with gzip.open(src, "rb") as fin, open(dst, "wb") as fout:
            shutil.copyfileobj(fin, fout, CHUNK)
    except (gzip.BadGzipFile, EOFError):
        dst.unlink(missing_ok=True)  # don't leave a half-written "restored" file behind
        raise
    return {"source": str(src), "restored": str(dst), "bytes": dst.stat().st_size}


def _sizes(src, dst, level):
    a, b = src.stat().st_size, dst.stat().st_size
    ratio = b / a if a else None
    return {
        "source": str(src),
        "output": str(dst),
        "level": level,
        "bytes_in": a,
        "bytes_out": b,
        "ratio": ratio,  # gzip bytes / original bytes
        "reduction_percent": 100 * (1 - ratio) if ratio is not None else None,
    }
