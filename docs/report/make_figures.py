"""Regenerate the report's own figures in docs/report/figures/:
- arquitectura.png  : pipeline diagram
- captura_*.png     : REAL terminal output of scripts/demo.sh and pytest, rendered as images

Needs the dataset and the running SFTP container (./scripts/setup_sftp.sh).
Usage: .venv/bin/python docs/report/make_figures.py
"""
import os
import re
import subprocess
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "figures"
FONTS = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
INK, INK_2, BLUE = "#1f2328", "#59636e", "#257de0"

# ---------- architecture diagram -------------------------------------------


def arquitectura(path):
    fig, ax = plt.subplots(figsize=(11, 3.9))
    ax.set_xlim(0, 12.4)
    ax.set_ylim(0, 4.6)
    ax.axis("off")
    for y, label in ((2.95, "Procesamiento local"), (0.05, "Transferencia segura")):
        ax.add_patch(Rectangle((0, y), 9.75, 1.5, color="#f3f4f6", zorder=0))
        ax.text(0.1, y + 1.42, label, fontsize=8.5, color=INK_2, va="top", style="italic")

    boxes = {}

    def box(key, x, y, text, kind="step"):
        fill, edge = {"step": ("white", INK_2), "check": ("#e8f1fc", BLUE), "log": ("#eceef1", INK_2)}[kind]
        w = 1.9 if kind == "check" else 1.44
        p = FancyBboxPatch((x - w / 2, y - 0.38), w, 0.76, boxstyle="round,pad=0.02,rounding_size=0.08",
                           fc=fill, ec=edge, lw=1.1, zorder=2)
        ax.add_patch(p)
        ax.text(x, y, text, ha="center", va="center", fontsize=8.5, color=INK, zorder=3, linespacing=1.3)
        boxes[key] = (p, x, y)

    top, bottom = 3.6, 0.7
    box("ena", 0.95, top, "ENA\nSRR020192")
    box("fq", 2.7, top, "FASTQ\nMD5 verificado")
    box("an", 4.45, top, "analyze\nmétricas")
    box("gz", 6.2, top, "compress\ngzip L1 / L6")
    box("rs", 7.95, top, "restore")
    box("send", 6.2, bottom, "send\nSFTP / SSH")
    box("dst", 7.95, bottom, "servidor\ndestino")
    box("v1", 11.1, top, "SHA-256\noriginal = restaurado", "check")
    box("v2", 11.1, bottom, "SHA-256 enviado =\nrecibido (en destino)", "check")
    box("log", 11.1, 2.15, "integrity.jsonl", "log")

    def arrow(a, b, label=None):
        (pa, xa, ya), (pb, xb, yb) = boxes[a], boxes[b]
        ax.annotate("", xy=(xb, yb), xytext=(xa, ya), zorder=1,
                    arrowprops=dict(arrowstyle="-|>", color=INK_2, lw=1.1, patchA=pa, patchB=pb,
                                    shrinkA=1, shrinkB=1))
        if label:
            ax.text((xa + xb) / 2 + 0.08, (ya + yb) / 2, label, fontsize=8, color=INK_2, va="center")

    for a, b in (("ena", "fq"), ("fq", "an"), ("an", "gz"), ("gz", "rs"), ("rs", "v1"),
                 ("send", "dst"), ("dst", "v2"), ("v1", "log"), ("v2", "log")):
        arrow(a, b)
    arrow("gz", "send", ".gz")
    fig.savefig(path, dpi=220, bbox_inches="tight", pad_inches=0.05, metadata={"Software": None})
    plt.close(fig)


# ---------- terminal captures ----------------------------------------------

BG, FG, DIM = (30, 30, 30), (212, 212, 212), (128, 128, 128)
ANSI = {31: (241, 76, 76), 32: (35, 209, 139), 33: (229, 229, 16), 34: (59, 142, 234),
        36: (41, 184, 219), 91: (241, 76, 76), 92: (35, 209, 139), 93: (245, 245, 67), 96: (41, 184, 219)}
SGR = re.compile(r"\x1b\[([0-9;]*)m")
OTHER_ESC = re.compile(r"\x1b\[[0-9;?]*[A-Za-ln-z]|\x1b\][^\x07]*\x07|\r")


def run(cmd):
    """Run `cmd` under a pseudo-terminal (so tools emit colors) and return its output."""
    env = {**os.environ, "COLUMNS": "100", "TERM": "xterm-256color", "PYTHONWARNINGS": "ignore",
           "DEMO_NOPAUSE": "1", "PATH": f"{ROOT / '.venv' / 'bin'}:{os.environ['PATH']}"}
    out = subprocess.run(["script", "-qec", cmd, "/dev/null"], cwd=ROOT, env=env,
                         capture_output=True, text=True).stdout
    out = OTHER_ESC.sub("", out)
    assert str(Path.home()) not in out, "capture would leak a personal path"
    return out


def render(lines, path, title, size=26):
    """Draw ANSI-colored lines as a terminal window screenshot."""
    reg = ImageFont.truetype(str(FONTS / "DejaVuSansMono.ttf"), size)
    bold = ImageFont.truetype(str(FONTS / "DejaVuSansMono-Bold.ttf"), size)
    cw = reg.getlength("M")
    lh, pad, bar = int(size * 1.45), int(size * 1.2), int(size * 1.9)
    cols = max(len(SGR.sub("", l)) for l in lines)
    img = Image.new("RGB", (int(cols * cw + 2 * pad), bar + len(lines) * lh + 2 * pad), BG)
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, img.width, bar), fill=(50, 50, 52))
    for i, c in enumerate(((255, 95, 86), (255, 189, 46), (39, 201, 63))):
        x, r = pad + i * size * 1.1, size * 0.33
        d.ellipse((x - r, bar / 2 - r, x + r, bar / 2 + r), fill=c)
    d.text((img.width / 2, bar / 2), title, font=reg, fill=(170, 170, 170), anchor="mm")
    for n, line in enumerate(lines):
        x, y = pad, bar + pad + n * lh
        color, font = FG, reg
        for k, part in enumerate(SGR.split(line)):
            if k % 2:  # SGR parameters
                for code in [int(c) for c in part.split(";") if c] or [0]:
                    if code == 0:
                        color, font = FG, reg
                    elif code == 1:
                        font = bold
                    elif code == 2:
                        color = DIM
                    elif code == 39:
                        color = FG
                    elif code in ANSI:
                        color = ANSI[code]
            elif part:
                d.text((x, y), part, font=font, fill=color)
                x += font.getlength(part)
    img.save(path, optimize=True)


def prompt(cmd):
    return f"\x1b[2m$ \x1b[0m\x1b[1m{cmd}\x1b[0m"


def section(out, start):
    """Lines of demo.sh output from the header containing `start` up to the next header."""
    lines = out.splitlines()
    i = next(n for n, l in enumerate(lines) if "━━" in l and start in SGR.sub("", l))
    j = next((n for n in range(i + 1, len(lines)) if "━━" in lines[n]), len(lines))
    return [l for l in lines[i:j] if SGR.sub("", l).strip()]


def capturas():
    demo = run("./scripts/demo.sh")
    render([prompt("./scripts/demo.sh")] + section(demo, "1 ·") + [""] + section(demo, "nivel 6"),
           OUT / "captura_analisis.png", "Genomix SecureNet — análisis, compresión y verificación")
    render(section(demo, "3 ·"), OUT / "captura_transferencia.png",
           "Genomix SecureNet — transferencia SFTP con hash en el destino")
    render(section(demo, "4 ·") + [""] + section(demo, "5 ·") + [""] + section(demo, "Registro"),
           OUT / "captura_fallos.png", "Genomix SecureNet — fallos provocados")
    full = run("python -m pytest -q -p no:cacheprovider --color=yes").splitlines()
    net = run("python -m pytest -v --no-header -p no:cacheprovider --color=yes tests/test_transfer.py").splitlines()
    net = [l for l in net if "::" in l or "passed" in l]
    render([prompt("python -m pytest -q")] + [l for l in full if l.strip()] + [""]
           + [prompt("python -m pytest -v tests/test_transfer.py")] + net,
           OUT / "captura_pruebas.png", "Genomix SecureNet — pruebas automatizadas")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    arquitectura(OUT / "arquitectura.png")
    capturas()
    print("\n".join(sorted(p.name for p in OUT.glob("*.png"))))
