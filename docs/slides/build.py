"""Build the defense slides: inject one real SRR020192 read per slide, then export a 16:9 PDF.

    python docs/slides/build.py            # index.html + PDF (needs Chrome/Chromium)
    CHROME=/path/to/chrome python docs/slides/build.py

Each slide's foot strip is read N of data/SRR020192.fastq: one bar per base,
colour = nucleotide, height = Phred quality (Phred+33).
"""
import glob
import os
import re
import shutil
import subprocess
import sys
from itertools import islice
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FASTQ = ROOT / "data" / "SRR020192.fastq"
PDF = HERE / "Genomix_SecureNet_defensa.pdf"
QMAX = 41


def reads(n):
    with open(FASTQ) as f:
        while n:
            rec = list(islice(f, 4))
            if len(rec) < 4:
                return
            yield rec[0][1:].split()[0], rec[1].strip(), rec[3].strip()
            n -= 1


def strip(rid, seq, qual, left=None):
    bars = "".join(
        f'<i class="{b if b in "ACGT" else "N"}" style="height:{max(4, round(100 * (ord(q) - 33) / QMAX))}%"></i>'
        for b, q in zip(seq, qual)
    )
    mean = f"{sum(ord(q) - 33 for q in qual) / len(qual):.2f}".replace(".", ",")
    return (f'<div><div class="q" role="img" aria-label="Lectura {rid}: {len(seq)} bases">{bars}</div>'
            f'<div class="qcap"><span>{left or f"lectura {rid} · {len(seq)} bases · altura = calidad Phred por base"}</span>'
            f'<span>Phred medio de esta lectura {mean}</span></div></div>')


def chrome():
    if os.environ.get("CHROME"):
        return os.environ["CHROME"]
    for name in ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable"):
        if shutil.which(name):
            return shutil.which(name)
    found = sorted(glob.glob(os.path.expanduser("~/.cache/ms-playwright/chromium-*/chrome-linux*/chrome")))
    return found[-1] if found else None


def main():
    if not FASTQ.exists():
        sys.exit(f"missing {FASTQ}: run ./scripts/fetch_dataset.sh first")
    src = (HERE / "slides.src.html").read_text(encoding="utf-8")
    n = len(re.findall(r"<!--Q:\d+-->", src))
    strips = [strip(*r) for r in reads(n)]
    # cover: dataset facts first, so the one read's mean is not read as the dataset's
    strips[0] = strip(*next(reads(1)), left="dataset: 41 892 lecturas · 7 791 533 bases · Phred medio 35,90 · barras = lectura SRR020192.1")
    html = re.sub(r"<!--Q:(\d+)-->", lambda m: strips[int(m.group(1))], src)
    (HERE / "index.html").write_text(html, encoding="utf-8")
    print(f"wrote {HERE / 'index.html'} ({n} slides)")

    exe = chrome()
    if not exe:
        sys.exit("no Chrome/Chromium found: set CHROME=/path/to/chrome to export the PDF")
    subprocess.run([exe, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={PDF}", (HERE / "index.html").as_uri()],
                   check=True, capture_output=True)
    print(f"wrote {PDF}")


if __name__ == "__main__":
    main()
