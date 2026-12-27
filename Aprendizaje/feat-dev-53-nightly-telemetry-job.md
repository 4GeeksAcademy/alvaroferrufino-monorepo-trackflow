# Ticket #DEV-53 — Exportación nocturna de telemetría

**Nombre de la rama:** `feat/dev-53-nightly-telemetry-job`

**Commit de implementación:** `a1620a6`, integrado en `main` mediante el merge commit `1865156` (PR #2).

> La prueba operativa real se ejecutó el 27 de diciembre de 2026 contra Supabase Session Pooler. No se incluyen credenciales ni datos de identidad del CSV.

## 1. Objetivo explicado de forma sencilla

El job nocturno toma una fotografía CSV de los eventos de telemetría de un día y después inicia el pipeline semanal de reporting que ya existía. Un cron, que es un reloj del sistema operativo, inicia el proceso a una hora programada sin depender de que haya workers de FastAPI atendiendo peticiones.

Además, cada intento queda anotado en `public.job_runs`. Esa tabla permite saber si el trabajo está en curso, terminó o falló, y evita lanzar dos veces el mismo job para la misma fecha.

## 2. Cambio registrado

La rama añade el runner de estados en `services/job_runner.py`, el comando independiente `scripts/nightly_export.py`, una migración para `public.job_runs`, pruebas y documentación operativa.

El comando exporta una fecha diaria desde `public.telemetry_events` y luego ejecuta `python -m data.pipelines.pipeline`. El pipeline de negocio calcula su propia semana ISO UTC cerrada; no lee el CSV recién exportado. Por eso la fecha diaria del job y la semana que procesa el pipeline son conceptos relacionados, pero no idénticos.

## 3. Cómo funciona cada pieza

- **`services/job_runner.py`:** crea una fila `pending`, la pasa a `processing` y termina en `completed` o `failed`. Guarda errores y fecha de finalización. En PostgreSQL mantiene un advisory lock de sesión en una conexión reservada durante toda la operación y lo libera en `finally`.
- **`services/api/migrations/20261227_001_create_job_runs.sql`:** crea la tabla de ejecuciones y un índice único parcial para `(job_name, target_date)` cuando el estado es `pending`, `processing` o `completed`. Una fila `failed` no bloquea un nuevo intento.
- **`scripts/nightly_export.py`:** consulta los eventos del día, escribe un CSV nuevo sin sobrescribir un destino existente y lanza el pipeline real como proceso hijo. Registra eventos con fecha, job y estado.
- **`services/api/database.py`:** mantiene el modo transaction pooler como predeterminado para compatibilidad. Un proceso que use una conexión directa o session pooler puede optar explícitamente por `TRACKFLOW_DATABASE_URL_MODE=direct` o `session`.
- **`tests/pipelines/test_nightly_export.py` y `services/api/tests/test_database_url_policy.py`:** cubren estados, concurrencia, idempotencia, reintentos, exportación y política de conexiones. Las pruebas SQLite usan un lock local de proceso; ese fallback no representa un lock distribuido entre varios procesos.
- **`docs/nightly-telemetry-job.md`:** explica el cron, las variables de entorno, el requisito de afinidad de sesión y el uso de la CLI.

## 4. Flujo de datos

```text
cron del sistema
      |
      v
scripts/nightly_export.py
      |
      +--> public.job_runs: pending -> processing -> completed|failed
      |
      +--> lectura de public.telemetry_events
      |          |
      |          v
      |    data/raw/telemetry_YYYY-MM-DD.csv
      |
      +--> python -m data.pipelines.pipeline
                    |
                    v
          tablas y auditoría en reporting
```

El CSV sirve como fotografía de auditoría diaria. El pipeline semanal vuelve a consultar PostgreSQL y decide su ventana de trabajo de manera independiente.

## 5. Estados, exclusión e idempotencia

La clave de negocio del job es el nombre y la fecha objetivo. El índice parcial impide crear otra ejecución activa o completada para esa pareja. Un fallo sí permite reintentar porque `failed` no participa en el índice.

El advisory lock de PostgreSQL evita que dos procesos compitan durante el trabajo completo. Debe ser un lock de sesión: el mismo backend PostgreSQL tiene que permanecer asignado mientras se exporta y se ejecuta el pipeline. Una fila `completed` también proporciona idempotencia duradera después de liberar el lock.

## 6. Decisiones de programación y conexión

- **Crontab:** la documentación propone `15 2 * * *`, todos los días a las 02:15 UTC. El scheduler vive fuera de FastAPI para que el horario y el ciclo de vida del job no dependan de workers web.
- **Session Pooler frente a Transaction Pooler:** el preflight inicial vio el puerto `6543`. Ese endpoint corresponde al transaction pooler y no se debe asumir que conserva la sesión necesaria para el advisory lock. El proceso de validación se reconstruyó temporalmente con el puerto `5432` del Session Pooler, manteniendo la contraseña ya cargada y sin guardarla en archivos del repositorio.
- **Modo explícito:** la ejecución usó `TRACKFLOW_DATABASE_URL_MODE=session`; `NIGHTLY_PIPELINE_COMMAND` quedó unset para invocar el pipeline real. El modo directo/session es opt-in y el puerto `6543` se rechaza bajo esos modos.
- **UTC:** cron usa UTC y el export predeterminado apunta al día UTC anterior para que el objetivo no dependa de la zona local de Los Ángeles o Zaragoza.

## 7. Verificación observada

La suite completa informó **128 pruebas aprobadas**, 12 warnings y 15 subtests; la selección de pruebas del nightly y de política de conexión informó **18 aprobadas** y 2 warnings. `git diff --check` pasó.

En la prueba real, `public.job_runs` no existía y se aplicó la migración. Se verificaron sus columnas y el índice único parcial. La primera ejecución para `TARGET_DATE=2026-12-26` finalizó en `completed`; el pipeline informó 4 eventos fuente, 2 filas de salida y 0 filas rechazadas. La segunda invocación registró `Already completed` y no relanzó el pipeline.

La consulta de `public.job_runs` encontró una fila `completed` para `nightly_export` y esa fecha. `reporting.pipeline_runs` mostró tres ejecuciones `Completed` para el día UTC en total; la ejecución reciente inmediatamente posterior al primer nightly también se verificó como `Completed`.

## 8. Alcance que quedó fuera

- No se añadió un scheduler de framework, `lifespan` de FastAPI ni `@repeat_every`.
- El pipeline no consume el CSV como entrada; exportación y cálculo semanal siguen siendo pasos separados.
- El CSV generado `data/raw/telemetry_2026-12-26.csv` se dejó local, sin seguimiento y fuera del commit. Contiene campos `user_id` y `session_id`, por lo que no se incluye en esta nota ni en el cambio versionado.
- No se guardaron credenciales en archivos del repositorio ni se incorporaron al commit.
- La repetición de la fecha completada valida idempotencia del job, no garantiza que el pipeline se ejecute nuevamente.

## 9. Aprendizajes

- Un cron del sistema es suficiente cuando basta un comando independiente y no se necesita acoplar la agenda al servidor web.
- El lock de sesión y el endpoint de base deben elegirse juntos: el transaction pooler puede romper la afinidad requerida.
- Un índice único parcial expresa qué estados bloquean otro intento y cuáles permiten recuperación.
- La idempotencia de la tabla de control evita repetir efectos después de una ejecución completada.
- La evidencia de un pipeline real debe distinguir la exportación diaria de la ventana semanal calculada por el propio pipeline.
- Un CSV puede contener datos identificadores aunque el resto del resultado sea agregado; hay que verificarlo antes de incorporarlo a Git.

## 10. Preguntas de entrevista

**¿Por qué usar crontab en vez de iniciar el job desde FastAPI?**

**Respuesta sencilla**
El reloj del sistema inicia el trabajo aunque no haya una petición web.

**Respuesta profesional**
El CLI tiene su propio proceso y el cron del host controla la frecuencia. Así el calendario no se duplica entre workers de FastAPI ni depende de su ciclo de vida.

**¿Por qué no usar el puerto 6543 para el advisory lock?**

**Respuesta sencilla**
Ese modo puede cambiar el servidor de base de datos que atiende la sesión entre operaciones.

**Respuesta profesional**
El job utiliza un advisory lock de sesión retenido durante toda la operación. El transaction pooler no garantiza afinidad de backend a través de límites de transacción; se usó el Session Pooler en el puerto 5432.

**¿Qué evita que una repetición cree otra fila?**

**Respuesta sencilla**
La tabla recuerda el job y la fecha, y el índice impide duplicar uno activo o ya terminado.

**Respuesta profesional**
El índice único parcial sobre `(job_name, target_date)` cubre `pending`, `processing` y `completed`. Los fallos quedan reintentables porque `failed` se excluye del predicado.

## 11. Resumen final

`feat/dev-53-nightly-telemetry-job` añade una exportación diaria coordinada por crontab, estados persistidos en `public.job_runs`, exclusión mediante advisory lock de sesión y llamada al pipeline semanal existente. La ejecución real completó una vez y la repetición quedó bloqueada por idempotencia. La conexión tuvo que usar Session Pooler en puerto 5432; el CSV con identificadores permanece local y sin seguimiento.
