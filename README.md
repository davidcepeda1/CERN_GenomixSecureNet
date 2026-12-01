# Genomix SecureNet

A reproducible command-line pipeline that takes a real public sequencing file (FASTQ), **validates and measures** it, **compresses** it losslessly with gzip, **transfers** it over **SFTP/SSH** to a second endpoint with a pinned host key, and **proves integrity** with SHA-256 at every step — while measuring the cost of each operation separately.

Academic prototype. Public data only; not a clinical system and not a certified security product.

| Step | Command | Requirement |
|---|---|---|
| Validate FASTQ + quality metrics | `genomix analyze` | RF01, RF02 |
| gzip level 1 / 6 + restore | `genomix compress`, `genomix restore` | RF03 |
| SHA-256 comparison + audit log | `genomix verify` | RF04 |
| SFTP upload + hash on destination | `genomix send` | RF05 |
| Repeated, separate measurements | `genomix bench` | RF06 |
| Tables and charts from measurements | `genomix report` | RF08 |

## Why this relates to CERN

CERN distributes and stores research data at very large scale (the [Worldwide LHC Computing Grid](https://home.cern/science/computing/grid/) and the [EOS storage system](https://home.cern/science/computing/storage/)). Reliable transport, file-integrity verification, reproducible processing and measured resource use are core practices there. This project applies the **same practices** to a small biology file. The link is methodological: this tool is not used by CERN and is not a contribution to WLCG or EOS.

## Dataset

| | |
|---|---|
| Source | European Nucleotide Archive (ENA, EMBL-EBI), run **SRR020192** (454 GS FLX, single) |
| URL | https://ftp.sra.ebi.ac.uk/vol1/fastq/SRR020/SRR020192/SRR020192.fastq.gz |
| Reference | Biopython Tutorial & Cookbook uses this run (41 892 reads) |
| `.fastq.gz` | 1 777 817 bytes, MD5 `4e17b14acdea2199a9dc3608cc4d2851` (matches ENA) |
| `.fastq` | 17 163 856 bytes, SHA-256 `f53d1d41719b0ddcd593fd69764aecc6bb8758b9197d8bf3014cc7fefeeff1e5` |

`scripts/fetch_dataset.sh` asks the ENA file-report API for the current location and MD5, downloads the file, **refuses to continue if the MD5 differs**, decompresses it, makes both copies read-only and records URL, access date, sizes, hashes and tool in [`data/PROVENANCE.json`](data/PROVENANCE.json). The data itself is not committed; it is re-downloaded from the official source.

**Documented discrepancies.** The Biopython tutorial quotes "~19 MB" uncompressed; the real file is 17.16 MB. ENA reports `base_count` = 8 645 461, but the FASTQ contains **7 791 533** bases (identical result from our parser, Biopython and `awk`). Our working hypothesis — not a verified fact — is that ENA's count describes the original 454 SRA run while the FASTQ holds only the biological read of each spot (all headers end in `/2`).

## Requirements

- Linux or WSL (the benchmark reads `/proc`)
- Python ≥ 3.10 (tested with 3.14)
- Docker with `docker compose` (for the test SFTP endpoint)
- OpenSSH client (`ssh`, `sftp`, `ssh-keygen`), `curl`, `gzip`, `git`

## Install

```bash
git clone https://github.com/davidcepeda1/CERN_GenomixSecureNet.git
cd CERN_GenomixSecureNet
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
source .venv/bin/activate           # the commands below assume the virtual environment is active
./scripts/fetch_dataset.sh          # download + verify SRR020192 into data/
```

## Usage

All commands: `python -m genomix <command> --help`.

```bash
# 1. Validate and measure the FASTQ (streaming; a malformed file gives an error, never partial metrics)
python -m genomix analyze data/SRR020192.fastq --out results/metrics.json

# 2. Compress at two levels and restore (never overwrites an existing file without --force)
python -m genomix compress data/SRR020192.fastq --level 1      # -> data/SRR020192.fastq.l1.gz
python -m genomix compress data/SRR020192.fastq --level 6      # -> data/SRR020192.fastq.l6.gz
python -m genomix restore  data/SRR020192.fastq.l6.gz          # -> data/SRR020192.fastq.l6.restored

# 3. Integrity: compare equivalent objects only (FASTQ vs restored FASTQ)
python -m genomix verify data/SRR020192.fastq data/SRR020192.fastq.l6.restored --log results/integrity.jsonl

# 4. Start the test SFTP endpoint, then send the gzip and verify its hash ON the destination
./scripts/setup_sftp.sh
python -m genomix send data/SRR020192.fastq.l6.gz
```

**Guided demo.** `./scripts/demo.sh` runs all of the above step by step (press Enter between steps), then two deliberate failures — one flipped byte and a refused connection — and opens the charts. It writes only to a temporary directory; `data/` and `results/` are not modified. `DEMO_NOPAUSE=1 ./scripts/demo.sh` runs it without pauses.

**Exit codes** (every command): `0` success · `1` operation failed (hash mismatch, transfer failure, refusing to overwrite) · `2` usage error · `3` invalid input (missing, unreadable, malformed or empty file).

### Metric definitions

| Metric | Definition |
|---|---|
| reads / bases | complete 4-line FASTQ records / sum of their sequence lengths |
| GC % | `100 × (G + C) / (A + C + G + T)`. Ambiguous IUPAC bases (`N`, `R`, …) are excluded from the denominator and reported as `ambiguous_bases` |
| mean Phred | `Σ Q / total bases`, Phred+33: `Q = ord(char) − 33`; valid characters `!`..`~` |
| compression ratio | `gzip bytes / FASTQ bytes`; reduction `= 100 × (1 − ratio)` |
| throughput | processed bytes / seconds, **MB = 10⁶ bytes** |

Any character outside the IUPAC alphabet, an incomplete record, a missing `@`/`+`, or a sequence/quality length mismatch stops the analysis with the file name and line number. Zero denominators yield `null`, never a division error.

## SFTP endpoint

`scripts/setup_sftp.sh` builds a minimal Alpine/OpenSSH container that accepts **key authentication only** for one unprivileged user, listening on `127.0.0.1:2222`. It generates a client key in `docker/keys/` (git-ignored) and pins the server's host key in `docker/known_hosts` (git-ignored). The host key is read **through Docker, not with `ssh-keyscan`**, so the first connection does not trust whatever answers on the port.

Every connection uses `BatchMode=yes`, `StrictHostKeyChecking=yes`, the project `known_hosts` file and `IdentitiesOnly=yes`. A changed or unknown host key aborts the transfer.

`genomix send` settings — command-line flag › environment variable › default:

| Flag | Environment variable | Default |
|---|---|---|
| `--host` | `GENOMIX_SFTP_HOST` | `127.0.0.1` |
| `--port` | `GENOMIX_SFTP_PORT` | `2222` |
| `--user` | `GENOMIX_SFTP_USER` | `genomix` |
| `--identity` | `GENOMIX_SFTP_IDENTITY` | `docker/keys/id_ed25519` |
| `--known-hosts` | `GENOMIX_SFTP_KNOWN_HOSTS` | `docker/known_hosts` |
| `--remote-dir` | `GENOMIX_SFTP_REMOTE_DIR` | `upload` |

A transfer counts as successful only if the upload succeeds **and** the SHA-256 computed on the destination equals the SHA-256 of the file sent. Every attempt — including failures — is appended to `results/integrity.jsonl`.

**Two machines on a LAN.** On the server: `SFTP_BIND=<lan-ip> ./scripts/setup_sftp.sh`, append the client's *public* key to `docker/keys/authorized_keys`, and run `docker compose -f docker/docker-compose.yml restart`. On the client, compare the host-key fingerprint shown by the server with `ssh-keyscan -p 2222 <lan-ip> | ssh-keygen -lf -` **before** adding it to its `known_hosts`. Then `GENOMIX_SFTP_HOST=<lan-ip> python -m genomix send …`. See [`docs/SECURITY.md`](docs/SECURITY.md).

## Tests

```bash
python -m pytest -v
```

| Test | File | What it checks |
|---|---|---|
| PV01 | `tests/test_fastq.py` | SRR020192: 41 892 reads, 7 791 533 bases, mean Phred equal to Biopython's |
| PV02 | `tests/test_fastq.py` | synthetic file: 2 reads, 8 bases, 75 % GC, mean Phred 20 |
| PV03 / PV04 | `tests/test_fastq.py` | incomplete record / length mismatch → error with line number, no metrics |
| PV05 | `tests/test_compress.py` | levels 1 and 6 restore byte-identical content; `gzip -t` accepts the files |
| PV06 | `tests/test_transfer.py` | real SFTP session; destination hash = sent hash |
| PV07 | `tests/test_integrity.py`, `tests/test_transfer.py` | one flipped byte / remote hash mismatch is reported as failure |
| PV08 | `tests/test_transfer.py` | refused connection → controlled error, exit 1, logged as not ok |
| PV09 | `tests/test_bench_report.py` | deleting and regenerating tables and charts gives identical bytes |

Tests that need the dataset or the SFTP container are skipped with a message when those are absent.

## Reproducing the measurements

```bash
./scripts/setup_sftp.sh
python -m genomix bench --reps 5 --transfer 6 --label loopback
python -m genomix report
```

Each trial runs in a **fresh Python process**. Instruments: wall time `time.perf_counter` (operation only); CPU time `time.process_time` (`cpu_util = cpu / wall`, ≈1 means CPU-bound); memory = peak RSS (`VmHWM`) of the trial process, which includes the interpreter (the `baseline` stage measures that floor). `disk_copy` forces data to disk with `fsync` as a disk reference; `ssh_handshake` measures one SSH connection without data. Every run writes `results/runs/<run>/trials.csv` (each individual trial) and `environment.json` (OS, CPU, RAM, Python, zlib, OpenSSH, **git commit**).

## Results (loopback, 10 repetitions)

Full tables: [`results/summary.md`](results/summary.md). Both endpoints are on the **same machine**: this validates SFTP but does not represent network performance.

| Stage | Time (mean ± sd) | Throughput | Note |
|---|---|---|---|
| analyze | 0.288 ± 0.004 s | 59.6 MB/s | CPU-bound (pure Python); peak RSS 21.3 MB vs 21.1 MB interpreter floor → constant memory |
| compress level 1 | 0.036 ± 0.001 s | 475 MB/s | 3.00 MB output, 82.5 % reduction |
| compress level 6 | 0.137 ± 0.004 s | 125 MB/s | 1.75 MB output, 89.8 % reduction — 3.8× slower for 7 points more reduction |
| restore level 1 / 6 | 0.039 / 0.036 s | ~440–485 MB/s | restore cost does not depend on the level |
| SSH handshake | 0.156 ± 0.011 s (n = 5) | — | fixed cost per connection |
| transfer (level 6) | 0.392 ± 0.024 s | 4.5 MB/s | includes two SSH connections (upload + remote hash): ~79 % of the time is connection setup, so this is latency, not bandwidth |

![Compression: size and time per level](results/figures/compression.png)
![Throughput per stage](results/figures/throughput.png)

## Limitations

- One small public sample (17 MB). Differences of milliseconds are close to measurement noise; repetitions and standard deviations are reported for that reason.
- Inputs are read through a warm OS page cache; only `disk_copy` measures the device.
- Loopback transfer measures SSH/SFTP overhead, not a real network, an institutional link or WLCG.
- SHA-256 detects modification against a trusted reference; it does not encrypt or authenticate the sender. Transport protection comes from SSH.

## Repository layout

```
genomix/        fastq.py · compress.py · integrity.py · transfer.py · bench.py · report.py · cli.py
tests/          pytest suite (PV01–PV09) + tests/data/synthetic.fastq
scripts/        fetch_dataset.sh · setup_sftp.sh
docker/         test SFTP endpoint (Dockerfile, sshd_config, entrypoint, compose)
data/           PROVENANCE.json (dataset itself is downloaded, not committed)
results/        runs/*/trials.csv + environment.json · summary.md/csv · figures/ · integrity.jsonl
docs/           PLAN.md · SECURITY.md · report and slides
```

## References

- CERN — [Worldwide LHC Computing Grid](https://home.cern/science/computing/grid/) · [Storage and EOS](https://home.cern/science/computing/storage/)
- ENA — [File download](https://ena-docs.readthedocs.io/en/latest/retrieval/file-download.html) · [File reports API](https://ena-docs.readthedocs.io/en/latest/retrieval/programmatic-access/file-reports.html)
- Biopython — [Tutorial & Cookbook (SRR020192)](https://biopython.org/docs/latest/Tutorial/chapter_cookbook.html)
- Python — [gzip](https://docs.python.org/3/library/gzip.html) · [hashlib](https://docs.python.org/3/library/hashlib.html) · [time](https://docs.python.org/3/library/time.html)
- OpenSSH — [sftp(1)](https://man.openbsd.org/sftp.1) · [ssh(1)](https://man.openbsd.org/ssh.1)
