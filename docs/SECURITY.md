# Modelo de seguridad — Genomix SecureNet

> **Borrador para revisión del integrante de TICs (tarea T2 de `docs/PLAN.md`).**
> Antes de la entrega: leerlo entero, ejecutar los comandos de la §6 y poder explicar cada fila de la §4 sin leer.

## 1. Qué protegemos y qué no

El sistema mueve un archivo **público** (SRR020192) entre dos extremos de laboratorio. El objetivo no es la confidencialidad de los datos —ya son públicos— sino demostrar dos propiedades verificables:

1. **Integridad:** el contenido que llega o se restaura es *exactamente* el original.
2. **Transporte protegido y autenticado:** el archivo viaja cifrado y solo hacia el servidor esperado, enviado por un cliente autorizado.

**Fuera de alcance** (Context.md §5): seguridad clínica, cumplimiento de normativa sanitaria, protección contra un atacante con acceso a cualquiera de los dos equipos, y alta disponibilidad.

## 2. Qué aporta cada mecanismo

| Mecanismo | Qué garantiza | Qué **no** garantiza |
|---|---|---|
| **SSH / SFTP** | Confidencialidad e integridad *en tránsito* (cifrado autenticado); autenticación del **servidor** (clave de host) y del **cliente** (clave pública) | Nada sobre el archivo antes de enviarlo o después de recibirlo |
| **SHA-256** | Detecta cualquier modificación respecto a una **referencia confiable** (resistencia a colisiones y a segunda preimagen) | **No** cifra, **no** autentica al emisor y **no** da privacidad. Si un atacante puede cambiar el archivo *y* la referencia, el hash no lo detecta |
| **Registro `results/integrity.jsonl`** | Traza auditable de cada verificación y de cada intento de envío, también de los fallidos | No es a prueba de manipulación: es un archivo de solo-añadir por convención, sin firma |

**Idea clave para la defensa:** el hash y SSH son **complementarios**. SSH protege el canal; el hash demuestra, extremo a extremo, que lo que quedó en el disco del destino es lo que salió del origen (cubre también errores de disco o de software fuera del canal).

## 3. Qué hashes se comparan (y por qué no otros)

| Comparación | Dónde se calcula | Por qué |
|---|---|---|
| FASTQ original ↔ FASTQ restaurado | local (`genomix verify`, etapa `verify` del benchmark) | Demuestra compresión **sin pérdidas** |
| `.gz` enviado ↔ `.gz` recibido | origen (antes de enviar) y **destino** (`ssh … sha256sum`, tras recibir) | Demuestra transferencia íntegra. Calcularlo en el destino evita confiar en una copia local |

**Nunca** se compara el hash del FASTQ con el del `.gz`: son bytes distintos. Tampoco se espera que dos gzip del mismo contenido tengan el mismo hash si cambian la herramienta o los metadatos (fecha, nombre); por eso nuestro gzip fija `mtime=0` y lo verificable es el contenido restaurado.

## 4. Amenazas consideradas, control aplicado y evidencia

| Amenaza | Control | Evidencia (prueba o comando) |
|---|---|---|
| Servidor suplantado / *man-in-the-middle* | `StrictHostKeyChecking=yes` + `known_hosts` propio del proyecto; la clave de host se fija **sin TOFU** | `tests/test_transfer.py::test_forged_host_key_is_rejected`; §6 paso 3 |
| Primera conexión confiando a ciegas (TOFU) | Loopback: la clave se lee por `docker compose exec` (canal de confianza). LAN: huellas comparadas a simple vista **fuera de banda** antes de guardarlas | `scripts/setup_sftp.sh`; README §"Two machines on a LAN" |
| Adivinar contraseñas | `PasswordAuthentication no`, `KbdInteractiveAuthentication no`; la cuenta no tiene contraseña utilizable (`genomix:*`) | §6 paso 4 |
| Acceso como administrador | `PermitRootLogin no`, `AllowUsers genomix`, usuario sin privilegios | `docker/sshd_config`, `docker/Dockerfile` |
| Archivo alterado o truncado | SHA-256 en el destino comparado con el del origen; gzip corrupto o truncado se rechaza y no deja salida a medias | PV07: `test_one_flipped_byte_is_detected`, `test_hash_mismatch_is_reported_as_failure`; `test_truncated_gzip_fails` |
| Fallo de red marcado como éxito | Solo es éxito si la subida termina **y** los hashes coinciden; todo intento se registra con `ok` | PV08: `test_connection_refused_raises_and_logs_failure` |
| Inyección de comandos o rutas por el nombre remoto | Nombres validados (`[A-Za-z0-9._-]`); argumentos citados con `shlex.quote` | `test_unsafe_remote_names_are_rejected` (`../escape`, `x;rm -rf ~`) |
| Secretos en el repositorio | Clave privada, `authorized_keys`, `known_hosts` y `.env` en `.gitignore` (también si son enlaces simbólicos); ninguna contraseña en el código; configuración por argumentos o variables `GENOMIX_SFTP_*` | `git status` limpio; `git ls-files docker/` |
| Exposición del servidor a la red | El contenedor escucha solo en `127.0.0.1`; la IP de LAN es opcional (`SFTP_BIND`) y solo durante la prueba | `docker/docker-compose.yml` |
| Fuga de datos personales en resultados publicados | Rutas guardadas relativas al proyecto (sin el usuario ni el directorio personal) | `grep -r /home/ results/` no devuelve nada |
| Sobrescribir el archivo fuente | `compress`/`restore` se niegan a sobrescribir sin `--force`; el dataset queda en solo lectura | `test_refuses_to_overwrite_without_force`, `test_refuses_source_as_destination` |

## 5. Prácticas prohibidas que **no** usamos (Context.md §8)

- `StrictHostKeyChecking=no` o `UserKnownHostsFile=/dev/null` para "hacer que funcione".
- Contraseñas o claves privadas en el repositorio o en el código.
- Enviar datos a servicios de terceros.

## 6. Demostración en vivo (≈ 3 minutos)

La demo escribe en un registro aparte (`/tmp/demo.jsonl`) para **no alterar** `results/integrity.jsonl`, que es evidencia publicada del experimento.

```bash
./scripts/setup_sftp.sh                                                  # 1. muestra la huella SHA256 fijada
python -m genomix send data/SRR020192.fastq.gz --log /tmp/demo.jsonl      # 2. éxito: sha256_sent == sha256_received
python -m pytest -k forged_host_key -v                                    # 3. clave de host falsa → rechazada
ssh -p 2222 -o BatchMode=yes -o PubkeyAuthentication=no \
    -o UserKnownHostsFile=docker/known_hosts genomix@127.0.0.1 true      # 4. sin clave → "Permission denied (publickey)"
docker compose -f docker/docker-compose.yml stop
python -m genomix send data/SRR020192.fastq.gz --log /tmp/demo.jsonl; echo "exit $?"   # 5. servidor caído → error controlado, exit 1
docker compose -f docker/docker-compose.yml start
tail -1 /tmp/demo.jsonl                                                   # 6. el fallo quedó registrado con "ok": false
```

## 7. Limitaciones

- Las dos partes están en la misma máquina (o en la misma LAN): no se evalúa un atacante real en la red.
- El registro de integridad no está firmado; un atacante con acceso al disco del origen podría editarlo. Mejora posible: firmar cada entrada o enviarla a un sistema de registro externo.
- La clave privada del cliente no tiene frase de paso (necesario para el modo no interactivo del laboratorio). En producción se usaría `ssh-agent` o una clave con frase de paso y permisos restringidos.
- El destino acepta una *shell* para calcular `sha256sum`. En producción se restringiría la clave con `command=` en `authorized_keys` o se usaría `ForceCommand internal-sftp` y otra vía para verificar.
