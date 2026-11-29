#!/usr/bin/env bash
# Download SRR020192 from ENA, verify against ENA's published MD5,
# decompress, and record provenance in data/PROVENANCE.json.
set -Eeuo pipefail
for cmd in curl md5sum sha256sum gzip; do
  command -v "$cmd" >/dev/null || { printf "error: missing dependency: %s\n" "$cmd" >&2; exit 3; }
done

ACC=SRR020192
DATA_DIR="$(cd "$(dirname "$0")/.." && pwd)/data"
API="https://www.ebi.ac.uk/ena/portal/api/filereport?accession=${ACC}&result=read_run&fields=fastq_ftp,fastq_md5,fastq_bytes,read_count,base_count&format=tsv"

mkdir -p "$DATA_DIR"
cd "$DATA_DIR"

# Ask ENA for the current location + checksum (the link can move; never swap datasets silently).
read -r FTP MD5 BYTES READS BASES < <(curl -fsS "$API" | tail -n 1 | cut -f2-6)
URL="https://${FTP}"
GZ="${ACC}.fastq.gz"
FQ="${ACC}.fastq"

if [[ -e "$FQ" ]]; then
  echo "error: $DATA_DIR/$FQ already exists; refusing to overwrite the source copy" >&2
  exit 1
fi

echo "downloading $URL"
curl -fsS --retry 3 -o "$GZ" "$URL"

GOT_MD5=$(md5sum "$GZ" | cut -d' ' -f1)
if [[ "$GOT_MD5" != "$MD5" ]]; then
  echo "error: MD5 mismatch for $GZ (ENA $MD5, local $GOT_MD5)" >&2
  exit 2
fi

gzip -dk "$GZ"
chmod a-w "$GZ" "$FQ"   # keep untouched reference copies

cat > PROVENANCE.json <<EOF
{
  "accession": "$ACC",
  "source": "European Nucleotide Archive (ENA) / EMBL-EBI",
  "url": "$URL",
  "ena_filereport_api": "$API",
  "accessed_utc": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
  "tool": "$(curl --version | head -n1 | cut -d' ' -f1-2)",
  "ena_read_count": $READS,
  "ena_base_count": $BASES,
  "gz": {
    "name": "$GZ",
    "bytes": $(stat -c %s "$GZ"),
    "ena_bytes": $BYTES,
    "md5_ena": "$MD5",
    "md5_local": "$GOT_MD5",
    "sha256": "$(sha256sum "$GZ" | cut -d' ' -f1)"
  },
  "fastq": {
    "name": "$FQ",
    "bytes": $(stat -c %s "$FQ"),
    "sha256": "$(sha256sum "$FQ" | cut -d' ' -f1)"
  }
}
EOF
echo "ok: provenance written to $DATA_DIR/PROVENANCE.json"
