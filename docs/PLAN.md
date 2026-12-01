# Plan de trabajo — Genomix SecureNet

> Documento interno del equipo (2 integrantes). La especificación oficial es [`Context.md`](../Context.md): ante cualquier duda, **manda `Context.md`**.
> Entrega: **martes 1 de diciembre de 2026**. Defensa: **jueves 3 de diciembre de 2026**.

---

## 1. Qué estamos construyendo (en 30 segundos)

Un pipeline de línea de comandos en Python que:

1. **Lee** un archivo genómico real (FASTQ, run `SRR020192` de ENA) y valida que esté bien formado.
2. **Calcula métricas**: lecturas, bases, longitudes, % GC, calidad Phred media.
3. **Comprime** con gzip (niveles 1 y 6) y **restaura** sin pérdidas.
4. **Transfiere** el `.gz` por **SFTP (SSH)** a un segundo equipo, verificando la identidad del servidor.
5. **Demuestra integridad** con SHA-256: lo restaurado es idéntico al original y lo recibido idéntico a lo enviado.
6. **Mide** cada etapa (tiempo, MB/s, memoria), 3+ repeticiones, y genera tablas y gráficos.

---

## 2. Reparto

| Rol | Persona | Rama | Responsable de |
|---|---|---|---|
| **Pipeline de datos** | Integrante de Software | `feat/pipeline` | `fastq.py`, `compress.py`, `integrity.py`, CLI, `bench.py`, `report.py`, pruebas PV01–PV05, PV07, PV09 |
| **Red, seguridad e infraestructura** | Integrante de TICs | `feat/network` | Servidor SFTP, claves, `known_hosts`, prueba LAN entre dos portátiles, mediciones de transferencia, ficha del entorno, modelo de seguridad, PV06 y PV08 |
| **Asistente (Claude)** | — | — | Escribe y revisa código y pruebas; verifica cada merge contra `Context.md`. **No hace commits ni push**: el historial es del equipo |

**Regla de oro para la defensa:** cada uno debe poder explicar *toda* la arquitectura y ejecutar la demo completa, no solo su parte. El tribunal puede preguntar a cualquiera.

---

## 3. Estado actual (sábado 28)

| Hecho | Archivo | Cómo comprobarlo |
|---|---|---|
| Descarga del dataset con verificación MD5 contra ENA y registro de procedencia | `scripts/fetch_dataset.sh`, `data/PROVENANCE.json` | `./scripts/fetch_dataset.sh` |
| Servidor SFTP de prueba (Alpine + OpenSSH, solo clave, solo `127.0.0.1:2222`) | `docker/` | `./scripts/setup_sftp.sh` |
| Clave del host fijada por canal de confianza (no `ssh-keyscan` a ciegas) | `scripts/setup_sftp.sh` → `docker/known_hosts` | ver tarea T1 y "TOFU" en §8 |
| SHA-256 por bloques + registro JSONL de integridad + comando `verify` | `genomix/integrity.py`, `genomix/cli.py` | `.venv/bin/python -m pytest` |
| Prueba manual SFTP: subida real, hash remoto igual, host falso rechazado, contraseña rechazada | — | comandos justo debajo |

**Conexión SFTP manual** (para practicar; tras `./scripts/setup_sftp.sh`):

```bash
sftp -i docker/keys/id_ed25519 -P 2222 \
     -o StrictHostKeyChecking=yes -o UserKnownHostsFile=docker/known_hosts \
     genomix@127.0.0.1
# dentro de sftp:  put data/SRR020192.fastq.gz upload/   ·   ls -l upload/   ·   exit

# hash calculado EN EL DESTINO (debe coincidir con sha256sum local):
ssh -i docker/keys/id_ed25519 -p 2222 -o StrictHostKeyChecking=yes \
    -o UserKnownHostsFile=docker/known_hosts genomix@127.0.0.1 sha256sum upload/SRR020192.fastq.gz
```

**Valores reales del dataset (verificados):**

| | Valor |
|---|---|
| `SRR020192.fastq.gz` | 1 777 817 bytes, MD5 `4e17b14acdea2199a9dc3608cc4d2851` (= ENA) |
| `SRR020192.fastq` | 17 163 856 bytes, SHA-256 `f53d1d41719b0ddcd593fd69764aecc6bb8758b9197d8bf3014cc7fefeeff1e5` |
| Lecturas | 41 892 (= ENA `read_count` = tutorial de Biopython = nuestro parser) |
| Bases en el FASTQ | 7 791 533 (nuestro parser = Biopython = `awk`) |
| Métricas (`genomix analyze`) | longitud 40–280 (media 185,99), GC 48,69 %, Phred medio 35,90, 12 684 bases `N` (todas con Q0) |

> **Discrepancias documentadas** (Context.md §3 pide registrar lo realmente obtenido):
> - El tutorial de Biopython dice "≈19 MB descomprimido"; el valor real es 17,16 MB.
> - ENA publica `base_count` = 8 645 461, pero el FASTQ contiene 7 791 533 bases (comprobado con tres herramientas independientes). Hipótesis: el run es 454 GS FLX y los encabezados terminan en `/2`, así que el FASTQ guarda solo la lectura biológica de cada *spot*, mientras que `base_count` describe el run SRA original. Se presenta como hipótesis, no como hecho.
> - Nuestro gzip nivel 6 (1 751 931 B) es más pequeño que el `.gz` de ENA (1 777 817 B). **No** se atribuye la diferencia al nivel: herramientas y metadatos distintos (Context.md §5).

---

## 4. Puesta en marcha (cualquier integrante, una sola vez)

Requisitos: Linux (o WSL), Python 3.10+, Docker con `docker compose`, cliente OpenSSH (`ssh`, `sftp`), `git`, `curl`.

```bash
git clone https://github.com/davidcepeda1/CERN_GenomixSecureNet.git
cd CERN_GenomixSecureNet
git switch dev

python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

./scripts/fetch_dataset.sh        # descarga SRR020192 a data/ (no se sube a GitHub)
./scripts/setup_sftp.sh           # levanta el servidor SFTP y fija su clave de host
.venv/bin/python -m pytest -q     # todas las pruebas deben pasar
```

Si algo falla aquí, **no sigas**: anota el error exacto y resuélvelo primero (o pégalo a Claude).

---

## 5. Cronograma

| Día | Software (`feat/pipeline`) | TICs (`feat/network`) |
|---|---|---|
| **Dom 29** | `fastq.py` (parser + métricas) con PV01–PV04; `compress.py` con PV05; comandos `analyze`, `compress`, `restore` | Tareas T1 y T2 (§6). Probar `genomix send` cuando esté listo (T3) |
| **Lun 30** | `bench.py` + `report.py` (CSV + gráficos); merge a `dev`; verificación contra `Context.md` | Tareas T4 (LAN) y T5 (mediciones + ficha del entorno) |
| **Mar 1** (mañana) | README en inglés, informe, diapositivas, prueba de clon limpio, tag `v1.0` en `main` → **ENTREGA** | Secciones propias del informe y diapositivas |
| **Mié 2** | Dos ensayos cronometrados (12–15 min) + preguntas cruzadas | ← igual |
| **Jue 3** | **Defensa** | ← igual |

**Si falta tiempo:** lo único recortable es la prueba LAN (T4). Se mide solo en loopback y se declara como limitación. Todo lo demás es obligatorio.

---

## 6. Tareas del integrante de TICs (paso a paso)

Cada tarea tiene: **objetivo**, **pasos**, **"hecho cuando"** y **qué entregar**. Si usas Claude, al final de cada tarea hay un *prompt sugerido*.

### T1 — Entender el servidor SFTP (dom, ~1 h)

**Objetivo:** poder explicar al tribunal cada línea de la configuración.

Lee y entiende estos 5 archivos:

| Archivo | Qué debes poder explicar |
|---|---|
| `docker/Dockerfile` | Por qué un usuario sin privilegios `genomix`, y por qué `chpasswd -e 'genomix:*'` (cuenta sin contraseña utilizable, pero no bloqueada para claves) |
| `docker/sshd_config` | Cada directiva: `PasswordAuthentication no`, `PermitRootLogin no`, `AllowUsers`, `internal-sftp`, `LogLevel VERBOSE` |
| `docker/entrypoint.sh` | Por qué la clave del host vive en un volumen (si cambiara en cada arranque, `known_hosts` dejaría de servir) |
| `docker/docker-compose.yml` | Por qué `127.0.0.1:2222` y no `0.0.0.0` |
| `scripts/setup_sftp.sh` | Por qué la clave del host se lee con `docker compose exec` y **no** con `ssh-keyscan` (ver §8, "TOFU") |

**Hecho cuando:** puedes explicar en voz alta, sin leer, qué pasa desde que escribes `sftp ...` hasta que el archivo llega.

*Prompt sugerido:* "Explícame línea por línea `docker/sshd_config` y `scripts/setup_sftp.sh` de este repo, y qué ataque evita cada decisión. Hazme después 5 preguntas de examen."

### T2 — Modelo de seguridad (dom, ~1,5 h)

**Objetivo:** escribir `docs/SECURITY.md` (1–2 páginas, irá resumido al informe).

Debe responder:

1. **Qué protege SSH/SFTP:** confidencialidad e integridad *en tránsito*, autenticación del servidor (clave de host) y del cliente (clave pública).
2. **Qué protege SHA-256:** detecta cualquier cambio respecto a una referencia confiable. **No** cifra, **no** autentica al emisor, **no** da privacidad (Context.md §5).
3. **Qué hashes se comparan y por qué:** FASTQ original vs FASTQ restaurado; `.gz` enviado vs `.gz` recibido. **Nunca** FASTQ vs `.gz` (son representaciones distintas).
4. **Gestión de secretos:** claves en `docker/keys/` (ignoradas por git), ninguna contraseña en el código, `.env` ignorado.
5. **Prácticas prohibidas que evitamos:** `StrictHostKeyChecking=no`, contraseñas en el repo, claves privadas publicadas.
6. **Límites:** no es un sistema clínico ni certificado; prueba en laboratorio local.

**Hecho cuando:** el documento existe y ambos lo han leído.

*Prompt sugerido:* "Con `Context.md` §5 y §8 y la carpeta `docker/`, ayúdame a redactar `docs/SECURITY.md` con estos 6 puntos. No exageres lo que el sistema garantiza."

### T3 — Probar `genomix send` (dom tarde, ~45 min)

Cuando Claude/Software suban `transfer.py` a `feat/network`:

```bash
git fetch && git switch feat/network
.venv/bin/python -m genomix send data/SRR020192.fastq.gz --help
```

Probar y anotar el resultado de:

| Caso | Resultado esperado |
|---|---|
| Envío normal | Código de salida 0, hash remoto = hash local, entrada en `results/integrity.jsonl` |
| Contenedor parado (`docker compose -f docker/docker-compose.yml stop`) | Error claro, código ≠ 0, **no** se registra como éxito (PV08) |
| `known_hosts` alterado | Conexión rechazada, código ≠ 0 |

**Hecho cuando:** los 3 casos se comportan como se espera; cualquier discrepancia se reporta con el mensaje exacto.

### T4 — Transferencia LAN entre dos portátiles (lun, ~2 h)

**Objetivo:** medir SFTP entre dos máquinas reales en la misma red. Context.md §7 advierte que dos contenedores en un equipo "validan el funcionamiento, pero no representan el desempeño de una red". Esta prueba responde a eso.

**Montaje:**

1. Ambos portátiles en la **misma red** (anotar: Wi-Fi o cable, nombre/tipo de red, si hay más tráfico).
2. **Portátil servidor** (el de TICs): levantar el contenedor escuchando en su IP de LAN (Claude adapta `setup_sftp.sh` para aceptar `SFTP_BIND=<ip>`). Abrir el puerto 2222 en el firewall solo durante la prueba.
3. **Portátil cliente**: copiar su clave pública (`docker/keys/id_ed25519.pub`) al servidor (USB o mensaje; es *pública*, no es secreta).
4. **Verificar la identidad del host fuera de banda** (punto fuerte para la defensa):
   - En el servidor: `ssh-keygen -lf <clave pública del host>` → muestra `SHA256:xxxx`.
   - En el cliente: `ssh-keyscan -p 2222 <ip>` y `ssh-keygen -lf -` sobre el resultado.
   - **Comparar las dos huellas a simple vista.** Solo si coinciden se guarda en `known_hosts`. Así no se confía a ciegas en la primera conexión.
5. Ejecutar `genomix send` contra la IP LAN; verificar hash.
6. Al terminar, cerrar el puerto del firewall y parar el contenedor.

**Hecho cuando:** hay al menos 3 transferencias LAN exitosas con hash verificado y una captura de pantalla (sin IPs públicas, usuarios reales ni claves).

### T5 — Mediciones de red y ficha del entorno (lun, ~1,5 h)

1. Ejecutar el benchmark de transferencia (3+ ensayos) en **loopback** y en **LAN** con `genomix bench` (el comando lo prepara Software/Claude).
2. Crear `results/ENVIRONMENT.md` con, **para cada portátil**:

| Campo | Cómo obtenerlo |
|---|---|
| Sistema operativo y kernel | `uname -a`, `cat /etc/os-release` |
| Python | `python3 --version` |
| CPU | `lscpu \| head -20` |
| RAM | `free -h` |
| Versiones de OpenSSH y Docker | `ssh -V`, `docker --version` |
| Red | tipo (Wi-Fi/cable), misma red sí/no, condiciones (hora, otros usuarios) |

3. Si un resultado es raro (p. ej. un ensayo mucho más lento), **no lo borres**: anótalo y explica la causa probable. Context.md §6–7 exige conservar observaciones individuales.

**Hecho cuando:** existen los CSV de transferencia y `results/ENVIRONMENT.md`.

---

## 7. Tareas del integrante de Software

| # | Tarea | Requisitos | Hecho cuando |
|---|---|---|---|
| S1 | `genomix/fastq.py`: parser progresivo (4 líneas por registro, sin cargar todo en memoria) y métricas | RF01, RF02 | PV01: 41 892 lecturas y 7 791 533 bases, igual que Biopython; PV02: el sintético da 2 lecturas, 8 bases, 75 % GC, Phred 20; PV03 y PV04 dan error explícito |
| S2 | `genomix/compress.py`: gzip nivel configurable y restauración | RF03 | PV05: niveles 1 y 6 restauran el FASTQ con SHA-256 idéntico; `gzip -t` acepta los archivos |
| S3 | Comandos `analyze`, `compress`, `restore` de la CLI | RF07 | Funcionan sin editar código; nunca sobrescriben el archivo fuente |
| S4 | `genomix/bench.py`: N repeticiones, `time.perf_counter`, memoria, MB/s → CSV | RF06 | CSV con cada ensayo individual y su entorno |
| S5 | `genomix/report.py`: tablas y 2 o más gráficos desde los CSV | RF08, PV09 | Al borrar los gráficos y regenerarlos, salen iguales |
| S6 | README en inglés | E1, RF07 | Alguien ajeno al proyecto reproduce todo siguiendo solo el README |

**Por cada módulo:** lee el código que escribe Claude, ejecútalo y pregunta lo que no entiendas *antes* de hacer el commit. Si no puedes explicarlo, no está terminado.

**Valores sintéticos de PV02** (para entender la prueba): lecturas `GGCA` y `CCGT` (6 G/C de 8 bases → 75 %), calidades `5555` (`ord('5') − 33 = 20`).

---

## 8. Conceptos que ambos deben dominar

| Concepto | Explicación corta |
|---|---|
| **Lectura progresiva** | Se procesa registro a registro; la memoria no crece con el tamaño del archivo |
| **Phred+33** | Calidad `Q = ord(carácter) − 33`. El carácter ASCII **no** es la puntuación |
| **GC %** | `100 × (G + C) / bases consideradas`. Hay que declarar qué se hace con `N` y otras bases ambiguas |
| **Tasa de compresión** | `bytes_gz / bytes_fastq`; reducción `= 100 × (1 − tasa)` |
| **MB vs MiB** | MB = 10⁶ bytes, MiB = 2²⁰ bytes. Usamos **MB (decimal)** en todo el proyecto |
| **Por qué no comparar hash FASTQ con hash .gz** | Son bytes distintos. Además, dos gzip del mismo contenido pueden diferir en metadatos (fecha) y restaurar lo mismo |
| **TOFU (trust on first use)** | Aceptar la clave del host la primera vez sin comprobarla. Lo evitamos leyendo la clave por un canal de confianza o comparando huellas fuera de banda |
| **Clave de host vs clave de usuario** | La del host prueba *quién es el servidor*; la del usuario prueba *quién es el cliente* |
| **Loopback vs LAN** | Loopback no pasa por la tarjeta de red: mide CPU y cifrado, no la red |
| **Relación con CERN** | Es **metodológica**: integridad, transferencia fiable, reproducibilidad (como en WLCG y EOS). **No** decir que CERN usa esta herramienta |

---

## 9. Flujo de git

```
main  ← solo versión final (tag v1.0 el martes)
 └── dev  ← integración; siempre debe pasar pytest
      ├── feat/pipeline   (Software)
      └── feat/network    (TICs)
```

1. Trabajar en la rama propia; commits pequeños con mensajes claros (`feat: fastq parser with streaming validation`).
2. Antes de unir a `dev`: `git pull origin dev`, ejecutar `pytest` y pedir a Claude la verificación contra `Context.md`.
3. Unir a `dev` al menos una vez al día (ramas cortas = menos conflictos).
4. **Nunca subir:** `data/` (salvo `PROVENANCE.json`), `docker/keys/`, `docker/known_hosts`, `.env`, `.venv/`. El `.gitignore` ya lo impide; revisa `git status` antes de cada commit.
5. Claude no hace commits ni push. El historial es del equipo.

---

## 10. Matriz de verificación contra Context.md

Se actualiza en cada merge. ✅ = cumplido con evidencia · 🟡 = parcial · ⬜ = pendiente

| Req. | Descripción | Evidencia | Estado |
|---|---|---|---|
| RF01 | Ingesta y validación FASTQ progresiva | `fastq.py`, `test_fastq.py` (PV03/PV04 + 6 casos malformados, ruta/directorio/vacío) | ✅ |
| RF02 | Métricas de contenido y calidad | `fastq.py` (políticas en el docstring), PV01/PV02 | ✅ |
| RF03 | gzip niveles 1 y 6 + restauración | `compress.py`, `test_compress.py` (PV05, `gzip -t`, no sobrescribe) | ✅ |
| RF04 | SHA-256 + registro de integridad | `integrity.py`, `test_integrity.py` | 🟡 (falta el flujo completo) |
| RF05 | SFTP real con verificación de host | `docker/`, `setup_sftp.sh`, prueba manual | 🟡 (falta `transfer.py`) |
| RF06 | Mediciones separadas, 3+ ensayos | `bench.py` (cada ensayo en proceso nuevo; tiempo, CPU, pico RSS, MB/s), `results/runs/*/` | 🟡 (falta la medición con transferencia tras el merge) |
| RF07 | CLI reproducible, códigos de salida | `cli.py`, README | 🟡 |
| RF08 | Tablas, gráficos, pruebas automáticas | `report.py` → `summary.md/csv` + 2 gráficos; `tests/` | ✅ |
| PV01–PV09 | Ver Context.md §6 | `tests/` | PV01–PV05, PV07, PV09 ✅ en `feat/pipeline`; PV06, PV08 ✅ en `feat/network` |
| E1 | Repositorio, README en inglés, dependencias, tag final | — | 🟡 |
| E2 | Referencia al dataset y su procedencia | `fetch_dataset.sh`, `PROVENANCE.json` | ✅ |
| E3–E6 | Pipeline, SFTP, pruebas, mediciones | — | ⬜ |
| E7 | Informe técnico de 4–6 páginas | `docs/` | ⬜ |
| E8 | Diapositivas y demo | `docs/` | ⬜ |

---

## 11. Checklist del martes (antes de entregar)

- [ ] Clon limpio en otra carpeta → seguir solo el README → todo funciona
- [ ] `pytest` en verde
- [ ] Gráficos regenerados desde los CSV (PV09)
- [ ] `git log` con historial comprensible; `git status` sin secretos
- [ ] Informe (4–6 páginas) y diapositivas (8–12) en el repositorio
- [ ] Tag `v1.0` en `main`
- [ ] Contenedor parado y puerto del firewall cerrado en ambos portátiles

---

## 12. Día de la defensa (jueves 3)

La descarga del dataset y la construcción del contenedor necesitan internet: **todo se prepara antes**. El día de la defensa no debe depender de la Wi-Fi.

### La noche anterior (o ≥ 1 h antes), en el portátil de la presentación

```bash
cd CERN_GenomixSecureNet
git pull                                  # última versión
source .venv/bin/activate
./scripts/fetch_dataset.sh                # solo si data/ no tiene el dataset (necesita internet)
sudo systemctl start docker               # el servicio Docker debe estar activo
./scripts/setup_sftp.sh                   # servidor SFTP (la primera vez necesita internet)
python -m pytest -q                       # debe dar "53 passed"
DEMO_NOPAUSE=1 ./scripts/demo.sh          # ensayo: debe terminar en "✔ demo completa"
```

### En la presentación (2 minutos antes del turno)

```bash
cd CERN_GenomixSecureNet
source .venv/bin/activate
docker compose -f docker/docker-compose.yml start   # por si el portátil se reinició
./scripts/demo.sh                                   # Enter tras explicar cada paso
```

Si algo falta (`.venv`, dataset o servidor SFTP), `demo.sh` lo avisa **al empezar** y dice qué ejecutar; no falla a mitad.

### Reparto de la demo (≈ 3 min)

| Paso de `demo.sh` | Explica | Qué decir en una frase |
|---|---|---|
| 1 · Análisis | Software | Lectura registro a registro; 41 892 lecturas = ENA y Biopython |
| 2 · Compresión niveles 1 y 6 | Software | Nivel 6 reduce más pero tarda ~3,8×; el SHA-256 restaurado es idéntico |
| 3 · Transferencia SFTP | TICs | Clave de host fijada; el hash se calcula **en el destino** y coincide |
| 4 · Byte alterado | TICs | Un solo bit cambiado → discrepancia → código de salida 1 |
| 5 · Servidor caído | TICs | Error controlado; **no** se registra como transferencia correcta |
| Gráficos finales | Software | Resultados de 10 repeticiones; el handshake SSH domina la transferencia |

### Para evitar sustos

- [ ] Fuente de la terminal grande (Ctrl + `+`) y pantalla completa: los hashes deben leerse desde el fondo.
- [ ] **Plan B:** grabación o capturas de cada paso de la demo, por si fallan el proyector o Docker.
- [ ] Portátil con cargador (el ahorro de energía altera tiempos y puede suspender Docker).
- [ ] Usar el portátil donde se ensayó. Si se cambia de equipo, repetir antes la preparación completa.
- [ ] **Nunca** abrir `docker/keys/` en pantalla: contiene la clave privada.
- [ ] Al terminar: `docker compose -f docker/docker-compose.yml stop`.
