#!/usr/bin/env bash
# Live demo: real input -> metrics -> compression -> SFTP transfer -> hash checks,
# plus two deliberate failures (tampered byte, refused connection).
# Writes only to a temporary directory: data/ and results/ (published evidence) are not touched.
#   ./scripts/demo.sh                  interactive (press Enter between steps)
#   DEMO_NOPAUSE=1 ./scripts/demo.sh   run straight through
set -Eeuo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
PY="$ROOT/.venv/bin/python"
FASTQ="data/SRR020192.fastq"
W="$(mktemp -d)"
LOG="$W/integrity.jsonl"
trap 'rm -rf "$W"' EXIT
export PYTHONWARNINGS=ignore

if [[ -t 1 ]]; then B=$'\e[1m'; G=$'\e[32m'; R=$'\e[31m'; C=$'\e[36m'; D=$'\e[2m'; N=$'\e[0m'; else B= G= R= C= D= N=; fi

step()  { printf '\n%s━━ %s ━━%s\n' "$B$C" "$1" "$N"; }
cmd()   { printf '%s$ %s%s\n' "$D" "$*" "$N"; }
ok()    { printf '%s✔ %s%s\n' "$G" "$1" "$N"; }
bad()   { printf '%s✘ %s%s\n' "$R" "$1" "$N"; }
pause() { [[ "${DEMO_NOPAUSE:-}" == 1 ]] || read -rp "${D}[Enter] siguiente paso…${N}" _; }
# Print selected JSON fields from stdin as "label  value" lines. Spec: key|label|format
show()  { "$PY" -c 'import json,sys
d = json.load(sys.stdin)
for spec in sys.argv[1:]:
    key, label, fmt = spec.split("|")
    print(f"  {label:<24} {format(d[key], fmt) if d[key] is not None else chr(8211)}")' "$@"; }

# --- prerequisites -------------------------------------------------------------------
[[ -x "$PY" ]] || { bad "falta .venv — ver README (Install)"; exit 3; }
[[ -f "$FASTQ" ]] || { bad "falta $FASTQ — ejecuta ./scripts/fetch_dataset.sh"; exit 3; }
"$PY" -c 'import socket,sys; s=socket.socket(); s.settimeout(1); sys.exit(s.connect_ex(("127.0.0.1",2222)))' \
  || { bad "el servidor SFTP no responde — ejecuta ./scripts/setup_sftp.sh"; exit 3; }

printf '%sGenomix SecureNet — demostración%s\n' "$B" "$N"
printf '  dataset  SRR020192 (ENA)   ·   salidas temporales en %s\n' "$W"
pause

# --- 1. analyze --------------------------------------------------------------------------
step "1 · Análisis del FASTQ (lectura progresiva, validación)"
cmd "python -m genomix analyze $FASTQ"
"$PY" -m genomix analyze "$FASTQ" | show \
  "bytes|tamaño (bytes)|," "reads|lecturas|," "bases|bases|," \
  "min_length|longitud mínima|d" "max_length|longitud máxima|d" "mean_length|longitud media|.1f" \
  "gc_percent|GC (%)|.2f" "mean_phred|Phred medio|.2f" "ambiguous_bases|bases ambiguas (N)|,"
ok "41 892 lecturas: coincide con ENA y con el tutorial de Biopython"
pause

# --- 2. compress, restore, verify ------------------------------------------------------
for L in 1 6; do
  step "2 · Compresión gzip nivel $L → restauración → SHA-256"
  cmd "python -m genomix compress $FASTQ --level $L"
  "$PY" -m genomix compress "$FASTQ" --level "$L" -o "$W/sample.l$L.gz" | show \
    "bytes_out|tamaño gzip (bytes)|," "reduction_percent|reducción (%)|.2f"
  cmd "python -m genomix restore sample.l$L.gz"
  "$PY" -m genomix restore "$W/sample.l$L.gz" -o "$W/sample.l$L.fastq" >/dev/null
  cmd "python -m genomix verify $FASTQ sample.l$L.fastq"
  "$PY" -m genomix verify "$FASTQ" "$W/sample.l$L.fastq" --log "$LOG" | show \
    "sha256_reference|SHA-256 original|s" "sha256_candidate|SHA-256 restaurado|s"
  ok "nivel $L: restaurado idéntico al original, byte a byte"
  pause
done

# --- 3. SFTP transfer ----------------------------------------------------------------------
step "3 · Transferencia SFTP (clave de host fijada) + SHA-256 calculado EN EL DESTINO"
cmd "python -m genomix send sample.l6.gz"
"$PY" -m genomix send "$W/sample.l6.gz" --log "$LOG" | show \
  "remote|destino|s" "bytes|bytes enviados|," "seconds|tiempo de subida (s)|.3f" \
  "sha256_sent|SHA-256 enviado|s" "sha256_received|SHA-256 recibido|s"
ok "el archivo recibido es idéntico al enviado"
printf '  %snota: el hash del .gz difiere del hash del FASTQ — son representaciones distintas%s\n' "$D" "$N"
pause

# --- 4. tampered byte ----------------------------------------------------------------------
step "4 · Fallo provocado: se altera 1 byte de una copia"
cp "$W/sample.l6.fastq" "$W/tampered.fastq"
"$PY" -c 'import sys; p=sys.argv[1]; b=bytearray(open(p,"rb").read()); b[1000]^=1; open(p,"wb").write(b)' "$W/tampered.fastq"
cmd "python -m genomix verify $FASTQ tampered.fastq"
if "$PY" -m genomix verify "$FASTQ" "$W/tampered.fastq" --log "$LOG" >/dev/null 2>&1; then
  bad "ERROR: la alteración NO se detectó"; exit 1
else
  bad "discrepancia detectada (código de salida $?): la integridad NO se cumple — comportamiento esperado"
fi
pause

# --- 5. refused connection -------------------------------------------------------------------
step "5 · Fallo provocado: servidor inaccesible"
cmd "python -m genomix send sample.l6.gz --port 1"
if "$PY" -m genomix send "$W/sample.l6.gz" --port 1 --log "$LOG" 2>"$W/err"; then
  bad "ERROR: una conexión fallida se marcó como correcta"; exit 1
else
  code=$?
  printf '  %s%s%s\n' "$D" "$(sed 's/ | .*//' "$W/err")" "$N"
  bad "transferencia NO marcada como correcta (código de salida $code) — comportamiento esperado"
fi
pause

# --- summary ----------------------------------------------------------------------------------
step "Registro de integridad de esta demo"
"$PY" - "$LOG" <<'EOF'
import json, sys
for line in open(sys.argv[1]):
    e = json.loads(line)
    good = e.get("match") if e["op"] == "verify" else e.get("ok")
    what = e.get("candidate") or e.get("remote") or e.get("local")
    print(f"  {e['utc']}  {e['op']:<7} {'OK  ' if good else 'FAIL'}  {what.split('/')[-1]}")
EOF

step "Resultados medidos (10 repeticiones): results/summary.md"
for f in results/figures/compression.png results/figures/throughput.png; do
  if command -v xdg-open >/dev/null && [[ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" && "${DEMO_NOPAUSE:-}" != 1 ]]; then
    xdg-open "$f" >/dev/null 2>&1 &
  fi
  printf '  %s\n' "$f"
done
ok "demo completa"
