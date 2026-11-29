**GUÍA DE ASIGNACIÓN TÉCNICA / PROYECTO 02**

# Genomix SecureNet

_Procesamiento de datos científicos, compresión y transferencia segura con verificación de integridad_

| **Ámbito** | **Condición de ejecución**                                                                                                          |
| ---------- | ----------------------------------------------------------------------------------------------------------------------------------- |
| Equipo     | Cuatro estudiantes; planificación y organización interna autónomas.                                                                 |
| Plazo      | Entrega martes 1 de Diciembre                                                                                                       |
| Modalidad  | Prototipo académico reproducible; datos públicos; infraestructura de prueba controlada.                                             |
| Producto   | Pipeline ejecutable, análisis FASTQ, compresión comparativa, transferencia SFTP, integridad y resultados medidos.                   |
| Defensa    | Jueves 3 de Diciembre Exposición técnica ante un tribunal de ingenieros. Los cuatro integrantes intervienen y defienden el sistema. |

## 1 Encargo y propósito del proyecto

Se asigna el desarrollo de Genomix SecureNet: un pipeline que reciba un archivo científico real, extraiga indicadores básicos de calidad, lo comprima, lo transfiera mediante un canal cifrado entre dos entornos de prueba y demuestre que el contenido recibido es idéntico al original. El proyecto debe medir, además, qué costo y qué beneficio aporta cada operación.

El trabajo se enfocará en software de procesamiento, manejo de archivos, redes e ingeniería de pruebas. No se solicita una plataforma hospitalaria, un sistema clínico ni un producto de seguridad certificado. La muestra elegida será de secuenciación genómica pública y pequeña para permitir una demostración completa.

**Resultado mínimo.** Un evaluador externo debe poder obtener el dataset indicado, ejecutar los comandos del repositorio, comprobar el análisis del archivo, observar una transferencia SFTP real, restaurar el contenido original y contrastar sus huellas SHA-256. El sistema deberá informar un fallo cuando el archivo se corrompa o no pueda transferirse.

## 2 Fundamento técnico y alineación con CERN

CERN gestiona grandes volúmenes de datos de investigación. La infraestructura Worldwide LHC Computing Grid (WLCG) integra recursos para almacenamiento, distribución y análisis de datos del LHC. CERN también ha desarrollado EOS, un sistema de almacenamiento diseñado inicialmente para las exigencias de sus experimentos. En ambos contextos son fundamentales el transporte fiable, la integridad de archivos, el procesamiento reproducible y el uso eficiente de recursos.

Genomix SecureNet estudia esos principios con un archivo FASTQ de biología, no con eventos del LHC. La relación con el CERN es, por tanto, metodológica y tecnológica: las prácticas de verificación, compresión, transferencia y observabilidad son transferibles al software científico y a las infraestructuras distribuidas. No se presentará el proyecto como una herramienta usada por CERN ni como una contribución al WLCG o a EOS.

[CERN — Worldwide LHC Computing Grid](https://home.cern/science/computing/grid/) \| [CERN — EOS y almacenamiento](https://home.cern/science/computing/storage/)

## 3 Datos de trabajo: origen, acceso y límites

La muestra principal será el archivo de lecturas SRR020192.fastq.gz, procedente del European Nucleotide Archive (ENA), repositorio científico público del EMBL-EBI. El tutorial oficial de Biopython lo utiliza como ejemplo y señala aproximadamente 2 MB comprimidos, 19 MB descomprimidos y 41 892 lecturas. El equipo comprobará los valores realmente obtenidos después de descargar la muestra y conservará el identificador SRR020192 en toda la documentación.

| **Elemento**       | **Especificación obligatoria**                                                                                      |
| ------------------ | ------------------------------------------------------------------------------------------------------------------- |
| Repositorio        | European Nucleotide Archive (ENA) / EMBL-EBI, run SRR020192.                                                        |
| Archivo de trabajo | SRR020192.fastq.gz; obtener el FASTQ descomprimido y conservar una copia sin modificaciones.                        |
| Referencia externa | Ejemplo SRR020192 del tutorial oficial de Biopython, que permite verificar número de lecturas.                      |
| Trazabilidad       | Registrar URL de descarga, nombre, tamaño en bytes, fecha de acceso, hash SHA-256 local y herramienta de obtención. |
| Restricción        | Datos de acceso público; no incorporar historiales médicos, identificadores personales ni archivos privados.        |

[ENA — Descarga de archivos](https://ena-docs.readthedocs.io/en/latest/retrieval/file-download.html) \| [Biopython — Ejemplo SRR020192](https://biopython.org/docs/latest/Tutorial/chapter_cookbook.html)

Descarga de referencia del dataset: [SRR020192.fastq.gz (ENA)](https://ftp.sra.ebi.ac.uk/vol1/fastq/SRR020/SRR020192/SRR020192.fastq.gz)

Si no es accesible desde su entorno, localizar la dirección vigente mediante los informes de archivos de ENA y documentar el cambio. No sustituirla silenciosamente por otro dataset.

FASTQ contiene registros de cuatro líneas: identificador (inicia con @), secuencia, separador (inicia con +) y caracteres de calidad. El número de bases y la cantidad de caracteres de calidad deben coincidir en cada lectura. Las puntuaciones Phred no deben confundirse con los códigos ASCII usados para representarlas.

## 4 Requisitos funcionales del prototipo

### RF 01 Ingesta y validación de FASTQ

El programa aceptará una ruta configurable, reconocerá FASTQ válido e informará registros incompletos o longitudes incompatibles entre secuencia y calidades. Debe gestionar errores de ruta, permisos y archivos vacíos. La lectura progresiva es obligatoria: no acumular todo el dataset en memoria solo para contar estadísticas.

**Criterio de cumplimiento.** Un archivo correcto se procesa completo; uno truncado o mal formado produce un error identificable sin generar métricas engañosas.

### RF 02 Indicadores de contenido y calidad

Calcular número total de lecturas, bases totales, longitud mínima, máxima y media de lectura, porcentaje global de GC y media global de calidad Phred por base. Se deben declarar las fórmulas utilizadas, tratar denominadores cero e indicar qué caracteres o registros se consideran inválidos.

**Criterio de cumplimiento.** Las métricas coinciden con una prueba manual de resultado conocido y con una lectura de referencia del dataset público.

### RF 03 Compresión y restauración sin pérdidas

Comprimir el archivo FASTQ original mediante gzip y restaurar el contenido. Comparar como mínimo dos configuraciones (por ejemplo, niveles 1 y 6), registrando duración, tamaño final y tasa de compresión. Los archivos generados deben poder abrirse con herramientas gzip estándar.

**Criterio de cumplimiento.** La copia restaurada en cada configuración coincide byte a byte con el FASTQ original; no se exige alcanzar una tasa de compresión predeterminada.

### RF 04 Huella de integridad SHA-256

Calcular SHA-256 del FASTQ original y del contenido restaurado; verificar igualdad. Registrar, por separado, el hash del archivo comprimido antes del envío y el del archivo comprimido recibido. La referencia de comparación debe conservarse en un registro fiable del experimento.

**Criterio de cumplimiento.** Los hashes pertinentes coinciden en transferencias correctas; una modificación intencional de bytes se detecta como discrepancia.

### RF 05 Transferencia protegida entre dos extremos

Implementar o automatizar una transferencia real por SFTP sobre SSH entre origen y destino de prueba. Los extremos pueden ser máquinas locales, máquinas virtuales, WSL o contenedores con servicio SSH; no se necesita una cuenta CERN. Debe verificarse la identidad del host y evitar secretos embebidos en código o repositorios.

**Criterio de cumplimiento.** Un tercero puede reproducir una sesión SFTP, ver el archivo recibido y verificar integridad. Una copia local sin SFTP no satisface este requisito.

### RF 06 Mediciones separadas y trazables

Medir individualmente análisis FASTQ, compresión, transferencia y restauración/verificación. Registrar tamaño de entrada/salida, tiempo por operación, rendimiento en MB/s y memoria según un instrumento declarado. Repetir al menos tres veces las operaciones evaluadas bajo condiciones comparables.

**Criterio de cumplimiento.** Se conservan mediciones individuales, entorno de prueba y resúmenes calculados desde resultados reales; se distinguen resultados de disco, CPU y red.

### RF 07 Ejecución reproducible y manejo de fallos

La solución dispondrá de comandos o un punto de entrada documentado para analizar, comprimir, transferir, restaurar y verificar. Informará rutas, mensajes de error y códigos de salida adecuados; no deberá borrar ni sobrescribir el archivo fuente sin advertencia.

**Criterio de cumplimiento.** El README permite repetir las funciones centrales sin editar variables internas del programa y explica cómo configurar el extremo SFTP.

### RF 08 Evidencia de ingeniería

Generar tablas y gráficos comparativos de compresión, tiempos y rendimiento, un registro de integridad y pruebas automatizadas. Una interfaz gráfica es opcional. La claridad del código, su modularidad y la trazabilidad del experimento tienen prioridad sobre efectos visuales.

**Criterio de cumplimiento.** Los resultados mostrados pueden reconstruirse a partir de los archivos de medición y del dataset identificado.

## 5 Definiciones técnicas y reglas de cálculo

| **Indicador**       | **Definición verificable**                                                                                                        |
| ------------------- | --------------------------------------------------------------------------------------------------------------------------------- |
| Lecturas y bases    | N.º de registros FASTQ completos; suma de longitudes de sus secuencias.                                                           |
| GC global (%)       | 100 × (cantidad de bases G + cantidad de bases C) / bases consideradas; documentar política para bases ambiguas.                  |
| Calidad Phred media | Suma de las puntuaciones numéricas Phred / número total de bases con calidad válida. Para FASTQ Phred+33, Q = ord(carácter) − 33. |
| Tasa de compresión  | Tamaño en bytes del gzip / tamaño en bytes del FASTQ original. Indicar también porcentaje de reducción = 100 × (1 − tasa).        |
| Rendimiento         | Bytes efectivamente procesados / segundos de la operación (convertir MB y MiB de forma consistente).                              |
| Integridad          | SHA-256(origen FASTQ) = SHA-256(FASTQ restaurado); y SHA-256(gzip enviado) = SHA-256(gzip recibido).                              |

**Regla importante.** El hash del FASTQ sin comprimir no tiene por qué coincidir con el hash del .gz: son representaciones binarias distintas. La comprobación correcta compara objetos equivalentes. Del mismo modo, generar un segundo gzip puede modificar metadatos del contenedor sin alterar el contenido recuperado.

Usar la muestra FASTQ descomprimida como entrada común de ambos niveles de gzip. No comparar el tamaño del .gz descargado con un .gz propio y atribuir toda la diferencia al nivel de compresión: podrían intervenir herramientas y metadatos diferentes.

El hash detecta cambios con una referencia confiable; no cifra archivos, no autentica por sí solo al emisor ni garantiza privacidad. Es SFTP/SSH el componente previsto para proteger el transporte. El proyecto no debe afirmar que alcanzó seguridad clínica integral o cumplimiento de normas sanitarias.

## 6 Modelo de pruebas y validación

Además del dataset SRR020192 se creará un archivo de prueba sintético y pequeño, diseñado

| **Prueba**                       | **Comportamiento esperado**                                                                                                        |
| -------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------- |
| PV 01 — Muestra pública          | Lectura completa de SRR020192 y contraste del número de lecturas con la referencia Biopython (41 892, si se descargó ese archivo). |
| PV 02 — Archivo sintético        | El programa produce exactamente 2 lecturas, 8 bases, 75 % GC y media Phred 20.                                                     |
| PV 03 — FASTQ incompleto         | Faltan líneas de un registro; el error es explícito y no se exporta un resultado aparentemente correcto.                           |
| PV 04 — Longitudes incompatibles | Secuencia y cadena de calidad de distinto tamaño; se detecta y reporta.                                                            |
| PV 05 — Compresión               | Gzip nivel 1 y nivel 6 se restauran y arrojan el hash SHA-256 del FASTQ original.                                                  |
| PV 06 — Envío SFTP               | Se transfiere el archivo comprimido entre extremos; se registra recepción y coincide su SHA-256.                                   |
| PV 07 — Alteración controlada    | Se modifica una copia de prueba de un archivo; el mecanismo de integridad acusa discrepancia.                                      |
| PV 08 — Error de conectividad    | Una conexión SFTP fallida produce un error controlado; no se marca como transferencia correcta.                                    |
| PV 09 — Reproducción             | Las métricas y los gráficos se generan nuevamente desde los datos de las ejecuciones.                                              |

Las pruebas de validación deben automatizarse mediante unittest, pytest o una opción equivalente. Las evidencias sobre SFTP pueden incluir logs técnicos depurados y capturas de una sesión de prueba, sin publicar contraseñas, claves privadas, direcciones sensibles ni información personal.

## 7 Diseño experimental y límites de interpretación

La comparación obligatoria es gzip nivel 1 frente a gzip nivel 6 usando exactamente el mismo FASTQ original. Se registrarán tamaño en bytes, tiempo de compresión, tiempo de restauración y verificación de integridad; cada configuración tendrá al menos tres mediciones. Se conservarán observaciones individuales para evitar conclusiones basadas en un solo ensayo.

Para transferencia, medir al menos un envío SFTP del archivo gzip seleccionado con repetición de tres ensayos bajo condiciones análogas. Anotar si los extremos están en la misma máquina, en la misma red o en distintas redes. Una prueba de dos contenedores sobre un mismo equipo valida el funcionamiento de SFTP, pero no representa el desempeño de una red institucional ni de WLCG.

| **Medición**  | **Información que deberá acompañarla**                                                                    |
| ------------- | --------------------------------------------------------------------------------------------------------- |
| Tiempo        | Herramienta monotónica empleada, duración de cada etapa, unidad y cantidad de repeticiones.               |
| Tamaño        | Bytes del FASTQ y de cada gzip; aclarar si MB (decimal) o MiB (binario).                                  |
| Memoria       | Indicador declarado (RSS, pico observado u otro) y forma de captura; no confundir con consumo energético. |
| Transferencia | Origen y destino de prueba, protocolo, tamaño enviado, tiempo y velocidad efectiva calculada.             |
| Entorno       | Sistema operativo, versión de Python, CPU/RAM aproximada, bibliotecas y condiciones de red.               |
| Análisis      | Resumen por configuración, dispersión entre repeticiones y explicación de resultados inesperados.         |

El tamaño del ejemplo público es intencionalmente reducido. Puede producir diferencias de rendimiento pequeñas o inestables y eso no invalida el proyecto. Si se prepara una carga ampliada para estrés, deberá identificarse inequívocamente como repetición técnica de la misma muestra, no como nuevas observaciones biológicas independientes.

## 8 Arquitectura de referencia e implementación

Python 3 es suficiente para el prototipo. Se recomienda Biopython (Bio.SeqIO) para el parseo científico, gzip y hashlib de la biblioteca estándar, time.perf_counter para mediciones y el cliente OpenSSH sftp o una biblioteca equivalente para el envío. Una solución CLI bien probada cumple el encargo; no es obligatorio desarrollar web, API, base de datos ni interfaz gráfica.

La organización interna del repositorio queda a criterio del equipo. Como orientación técnica, el sistema debería distinguir estas responsabilidades de software:

- Entrada y validación de FASTQ, con lectura progresiva y errores controlados.
- Cálculo y exportación de indicadores de secuenciación.
- Compresión gzip configurable y restauración del contenido.
- Transferencia SFTP, configuración de host/usuario/rutas y gestión segura de credenciales.
- Huellas SHA-256, comprobación de integridad y registro auditable del resultado.
- Medición del desempeño, generación de tablas y gráficos, pruebas automáticas y documentación.

El equipo deberá decidir la arquitectura final, las bibliotecas concretas, la forma de colaboración y su propia planificación. Se observará que las decisiones se reflejen en un código coherente, un historial de versiones comprensible y una demostración sólida; esta guía no prescribe el reparto de trabajo.

Para SFTP se exigirá autenticación válida y verificación de la clave del host. No se admitirán prácticas como colocar contraseñas en el repositorio, publicar claves privadas, usar parámetros que deshabiliten la verificación del servidor para ocultar errores, ni enviar información sensible a servicios de terceros. Un entorno local de laboratorio es suficiente.

## 9 Entregables obligatorios

- E1. Repositorio GitHub con código fuente, historial, versión final identificable, archivo de dependencias y README en inglés con instalación, ejecución y reproducción de pruebas.
- E2. Referencia precisa al dataset SRR020192: origen ENA, enlace válido, identificador, instrucciones de descarga, hash registrado y explicación del tratamiento de los datos.
- E3. Pipeline funcional para analizar FASTQ, generar métricas, comprimir con al menos dos niveles gzip, restaurar y verificar SHA-256 del contenido.
- E4. Demostración reproducible de transferencia SFTP entre dos extremos controlados, verificación de hash del archivo recibido y manejo de fallos de conexión.
- E5. Pruebas automatizadas del archivo sintético, entradas incorrectas, compresión/restauración e integridad, con instrucciones de ejecución y resultados.
- E6. Registros de al menos tres ensayos por configuración, tabla de compresión/tamaños/tiempos, resultados de transferencia, mediciones de memoria y al menos dos gráficos comparativos.
- E7. Informe técnico de 4 a 6 páginas: objetivo, relación con CERN, fuente de datos, arquitectura, metodología, pruebas, resultados medidos, análisis de decisiones y limitaciones.
- E8. Diapositivas para exposición y demostración ejecutable del sistema, preparadas para la defensa ante un tribunal de ingenieros.

El enlace único de entrega será el del repositorio con código, documentación, informe, resultados y diapositivas. Los archivos de gran tamaño podrán descargarse desde la fuente oficial; no es necesario duplicarlos en GitHub, siempre que el procedimiento para obtenerlos sea verificable. No se deben incluir credenciales, llaves privadas ni datos ajenos al experimento.

## 10 Presentación y defensa ante tribunal

La exposición y la defensa oral son obligatorias. Los cuatro integrantes participarán de manera sustantiva y deberán estar preparados para explicar y defender el sistema en su conjunto ante un tribunal de ingenieros. La organización y el orden de intervención quedan íntegramente a decisión del grupo.

Como referencia de extensión, se recomienda una presentación de 12 a 15 minutos con aproximadamente 8 a 12 diapositivas, seguida de la valoración oral del tribunal según su disponibilidad. La exposición debe presentar el problema que resuelve el prototipo, la conexión metodológica con CERN, el dataset elegido, el diseño del sistema, las pruebas de integridad, la transferencia protegida y resultados cuantitativos con límites claros.

En la demostración en vivo deberá verse una entrada real, la generación de métricas, una compresión, una transferencia al segundo extremo y la comprobación final de hashes. Los ensayos repetidos pueden mostrarse desde sus registros para no consumir todo el tiempo de exposición; deberá poder explicarse cómo reproducirlos.

La evaluación considerará funcionamiento, rigor de las pruebas, calidad del software, correcta interpretación de los conceptos de seguridad, reproducibilidad, manejo de fuentes científicas y defensa técnica. No se exige una división predeterminada de la presentación ni respuestas preparadas a un cuestionario.

## 11 Referencias oficiales y guías técnicas

Los enlaces se incluyen para orientar la implementación, justificar decisiones y facilitar la obtención de datos. Deben citarse en el informe las fuentes que realmente se utilizaron. Se diferencian referencias de CERN, datos científicos externos y herramientas de desarrollo.

### CERN: almacenamiento, computación y buenas prácticas

[CERN — Worldwide LHC Computing Grid (WLCG)](https://home.cern/science/computing/grid/)

> Motivación oficial de almacenamiento, distribución y análisis de datos del LHC; base para explicar la transferencia de métodos.

[CERN — Storage y sistema EOS](https://home.cern/science/computing/storage/)

> Ejemplo real de infraestructura de almacenamiento concebida para los desafíos del LHC.

[CERN — Computing](https://home.cern/science/computing/)

> Panorama general de la computación científica del laboratorio.

### Datos ENA y formato FASTQ

[ENA — Cómo descargar archivos](https://ena-docs.readthedocs.io/en/latest/retrieval/file-download.html)

> Procedimientos oficiales de obtención de archivos públicos y alternativas de descarga.

[ENA — Informes de archivos mediante API](https://ena-docs.readthedocs.io/en/latest/retrieval/programmatic-access/file-reports.html)

> Obtener metadatos, direcciones del FASTQ y checksums para la accesión elegida.

[Biopython — Cookbook (SRR020192)](https://biopython.org/docs/latest/Tutorial/chapter_cookbook.html)

> Ejemplo público concreto del archivo; referencia de 41 892 lecturas y procesamiento con Bio.SeqIO.

[Biopython — API Bio.SeqIO](https://biopython.org/docs/latest/api/Bio.SeqIO.html)

> Lector para secuencias FASTQ y consulta de calidades Phred.

[ENA — Estructura de archivos FTP](https://ena-docs.readthedocs.io/en/latest/retrieval/file-download/sra-ftp-structure.html)

> Ayuda para localizar la ruta original si cambia el enlace directo.

### Implementación, redes seguras, verificación y pruebas

[Python — gzip](https://docs.python.org/3/library/gzip.html)

> Compresión y descompresión de archivos; niveles y compatibilidad del formato.

[Python — hashlib](https://docs.python.org/3/library/hashlib.html)

> Cálculo progresivo de huellas SHA-256 y comparación de archivos equivalentes.

[OpenSSH/OpenBSD — Manual de sftp](https://man.openbsd.org/sftp.1)

> Cliente para transferir archivos sobre transporte cifrado SSH.

[OpenSSH/OpenBSD — Manual de ssh](https://man.openbsd.org/ssh.1)

> Autenticación de usuario y verificación de identidad del host remoto.

[Paramiko — API SFTP (opcional)](https://docs.paramiko.org/en/latest/api/sftp.html)

> Alternativa programática para SFTP cuando se justifique su uso.

[Python — Relojes y temporización](https://docs.python.org/3/library/time.html)

> Medir la duración de etapas mediante time.perf_counter.

[Python — unittest](https://docs.python.org/3/library/unittest.html)

> Crear y ejecutar pruebas automáticas del pipeline.

[psutil — Documentación](https://psutil.readthedocs.io/stable/)

> Registrar indicadores explícitos de memoria del proceso.

[GitHub — Buenas prácticas de repositorios](https://docs.github.com/en/repositories/creating-and-managing-repositories/best-practices-for-repositories)

> Documentación, estructura y trazabilidad de un proyecto verificable.
