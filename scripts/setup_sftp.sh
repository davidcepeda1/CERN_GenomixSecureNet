#!/usr/bin/env bash
# Start the test SFTP endpoint and pin its host key.
# Creates (gitignored): docker/keys/id_ed25519{,.pub}, docker/keys/authorized_keys, docker/known_hosts
set -Eeuo pipefail
for cmd in docker ssh-keygen; do
  command -v "$cmd" >/dev/null || { printf "error: missing dependency: %s\n" "$cmd" >&2; exit 3; }
done

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DOCKER="$ROOT/docker"
KEYS="$DOCKER/keys"
PORT=2222

mkdir -p "$KEYS"
chmod 700 "$KEYS"
if [[ ! -f "$KEYS/id_ed25519" ]]; then
  ssh-keygen -q -t ed25519 -N '' -C genomix-test-client -f "$KEYS/id_ed25519"
fi
cp "$KEYS/id_ed25519.pub" "$KEYS/authorized_keys"

docker compose -f "$DOCKER/docker-compose.yml" up -d --build

# Read the host public key through docker (trusted channel), not ssh-keyscan (trust-on-first-use).
for _ in $(seq 20); do
  HOSTKEY=$(docker compose -f "$DOCKER/docker-compose.yml" exec -T sftp cat /hostkeys/ssh_host_ed25519_key.pub 2>/dev/null) && break
  sleep 0.5
done
[[ -n "${HOSTKEY:-}" ]] || { echo "error: could not read host key from container" >&2; exit 1; }

echo "[127.0.0.1]:$PORT $(cut -d' ' -f1-2 <<<"$HOSTKEY")" > "$DOCKER/known_hosts"
echo "host key fingerprint (pinned in docker/known_hosts):"
ssh-keygen -lf "$DOCKER/known_hosts"
