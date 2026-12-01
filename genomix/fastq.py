"""Streaming FASTQ validation and quality metrics (RF01, RF02).

The file is read one 4-line record at a time, so memory use does not grow
with file size. Any malformed record raises FastqError and no metrics are
returned: a partial result would look valid but be wrong.

Policies (declared, Context.md §5):
- Sequence alphabet: IUPAC nucleotide codes, case-insensitive.
  A/C/G/T are "unambiguous"; every other IUPAC code (N, R, Y, ...) is
  "ambiguous". Any other character is invalid -> error.
- GC %   = 100 * (G + C) / (A + C + G + T). Ambiguous bases are excluded from
  the denominator and reported separately as `ambiguous_bases`.
- Quality encoding: Phred+33, Q = ord(char) - 33. Valid chars are '!'..'~'
  (Q 0..93); anything else -> error.
- Mean Phred = sum(Q over all bases) / total bases (ambiguous bases included,
  they carry their own quality, typically Q0).
- Zero denominators produce None, never a division error or a fake 0.
"""
from pathlib import Path

IUPAC = frozenset(b"ACGTURYKMSWBDHVNacgturykmswbdhvn")
PHRED_OFFSET = 33
QUAL_MIN, QUAL_MAX = ord("!"), ord("~")


class FastqError(ValueError):
    """A FASTQ file is malformed. `line` is 1-based, or None for whole-file errors."""

    def __init__(self, message, path, line=None):
        where = f"{path}:{line}" if line else str(path)
        super().__init__(f"{where}: {message}")
        self.line = line


def _records(path):
    """Yield (header_line_no, seq, qual) as bytes, validating structure."""
    with open(path, "rb") as f:
        line_no = 0
        while True:
            header = f.readline()
            if not header:
                return  # clean EOF at a record boundary
            line_no += 1
            start = line_no
            seq, plus, qual = f.readline(), f.readline(), f.readline()
            got = sum(1 for x in (seq, plus, qual) if x)
            line_no += got
            if got < 3:
                raise FastqError(f"incomplete record: expected 4 lines, found {1 + got}", path, start)
            header, seq, plus, qual = (x.rstrip(b"\r\n") for x in (header, seq, plus, qual))
            if not header.startswith(b"@"):
                raise FastqError("header line must start with '@'", path, start)
            if not plus.startswith(b"+"):
                raise FastqError("separator line must start with '+'", path, start + 2)
            if len(seq) != len(qual):
                raise FastqError(
                    f"sequence length {len(seq)} != quality length {len(qual)}", path, start + 1
                )
            if not seq:
                raise FastqError("empty sequence", path, start + 1)
            yield start, seq, qual


def analyze(path):
    """Validate the whole file and return a metrics dict. Raises FastqError / OSError."""
    path = Path(path)
    if path.is_dir():
        raise IsADirectoryError(21, "Is a directory", str(path))
    reads = total = gc = acgt = qsum = 0
    min_len = max_len = None
    for line, seq, qual in _records(path):
        if not IUPAC.issuperset(seq):
            bad = sorted({chr(c) for c in seq} - {chr(c) for c in IUPAC})
            raise FastqError(f"invalid sequence character(s) {bad}", path, line + 1)
        if min(qual) < QUAL_MIN or max(qual) > QUAL_MAX:
            raise FastqError("quality character outside Phred+33 range '!'..'~'", path, line + 3)
        n = len(seq)
        s = seq.upper()
        g_c = s.count(b"G") + s.count(b"C")
        reads += 1
        total += n
        gc += g_c
        acgt += g_c + s.count(b"A") + s.count(b"T")
        qsum += sum(qual) - PHRED_OFFSET * n  # bytes iterate as ints
        min_len = n if min_len is None else min(min_len, n)
        max_len = n if max_len is None else max(max_len, n)

    if reads == 0:
        raise FastqError("no FASTQ records (empty file)", path)

    return {
        "file": str(path),
        "bytes": path.stat().st_size,
        "reads": reads,
        "bases": total,
        "min_length": min_len,
        "max_length": max_len,
        "mean_length": total / reads,
        "gc_percent": 100 * gc / acgt if acgt else None,
        "ambiguous_bases": total - acgt,
        "mean_phred": qsum / total,
        "quality_encoding": "Phred+33",
    }
