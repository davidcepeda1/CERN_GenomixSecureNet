#!/bin/sh
set -e
# Host key lives in a volume so its fingerprint survives restarts/rebuilds.
[ -f /hostkeys/ssh_host_ed25519_key ] || ssh-keygen -q -t ed25519 -N '' -f /hostkeys/ssh_host_ed25519_key
install -d -m 700 -o genomix -g genomix /home/genomix/.ssh
install -m 600 -o genomix -g genomix /keys/authorized_keys /home/genomix/.ssh/authorized_keys
exec /usr/sbin/sshd -D -e
