# Procesamiento asíncrono de análisis de incidencias (DEV-55)

**Nombre de la rama:** `feat/dev-55-async-tasks-celery` (mergeada en `main`).

**Commit de implementación:** `c05ae8a59c89dbd0ad33e334d621ccb368f3cf35`.

**Alcance:** mover el análisis de CSV de incidencias a un worker asíncrono con Celery, Redis, reintentos y una dead-letter queue. No se modificó `uis/`.

## Qué problema resuelve

Analizar un CSV puede tardar más que una solicitud web normal o fallar por una dependencia temporal. Si la API esperara a que todo el cálculo terminara, el cliente permanecería conectado y podría agotar su tiempo de espera. DEV-55 hace que la API acepte el trabajo y lo encole; un proceso worker lo ejecuta aparte.

## Conceptos desde cero

- **Tarea asíncrona:** trabajo que se acepta ahora y se completa fuera de la solicitud que lo inició.
- **Cola:** lista persistente de trabajos pendientes que un worker va recogiendo.
- **Celery:** sistema que publica tareas y coordina su ejecución en procesos worker.
- **Redis:** servicio usado aquí como broker de mensajes y backend de resultados; no se envía el CSV completo a Redis.
- **Worker:** proceso separado que toma tareas de la cola y ejecuta el análisis.
- **Retry / reintento:** volver a ejecutar una tarea ante un error que podría ser temporal.
- **Backoff:** aumentar la espera entre reintentos para evitar golpear repetidamente una dependencia que falla.
- **DLQ (dead-letter queue):** almacenamiento de tareas que agotaron sus reintentos, para que el fallo no desaparezca sin registro.
- **Flower:** interfaz web de observabilidad para inspeccionar workers y tareas Celery.
- **Cold start / warm:** primera solicitud después de un periodo sin uso, frente a solicitudes posteriores con procesos y conexiones ya iniciados.

## Recorrido del trabajo

```text
[Cliente]
   |
   | POST /api/incidents/analyze (CSV)
   v
[FastAPI: valida y guarda el archivo]
   | publica solo file_path y upload_id
   v
[Redis: broker] ---> [Celery worker]
                          |
                          +--> analiza el CSV
                          +--> registra resultado/estado
                          +--> reintenta con espera 1s, 2s y 4s
                          +--> al agotar intentos, persiste en DLQ (PostgreSQL)

[Flower :5555] observa workers y tareas
```

La ruta deja de estar acoplada al tiempo de cálculo del análisis y puede responder con la aceptación del trabajo. El worker accede al archivo mediante la ruta compartida configurada; el mensaje Celery transporta referencias pequeñas, nunca bytes ni contenido CSV. Redis se configura con política `noeviction` para reducir el riesgo de que expulse mensajes por presión de memoria.

## Piezas construidas

- `services/celery_app.py` configura la aplicación Celery, Redis como broker/backend y límites de ejecución.
- `services/tasks/incident_analysis.py` implementa la tarea de análisis, instrumenta intentos/estados/duración y gestiona errores, retries y agotamiento.
- `services/api/main.py` acepta el CSV, lo persiste en el volumen compartido y publica la referencia junto al identificador de carga.
- `services/api/migrations/20261227_002_create_task_dead_letter_queue.sql` crea la persistencia PostgreSQL de la DLQ.
- `docker-compose.yml` incorpora los servicios y conexiones locales para Redis, worker y Flower; Flower queda publicado en el puerto `5555`.
- Las pruebas de `services/api/tests/test_incidents.py` cubren el contrato HTTP y la encolación.

## Reintentos y DLQ

La tarea permite hasta tres reintentos adicionales, con esperas crecientes de **1, 2 y 4 segundos**. El backoff da oportunidad a que un problema transitorio se resuelva sin reintentar en un bucle inmediato. Si la tarea sigue fallando al agotarse los intentos, se guarda en PostgreSQL con referencias y detalles operativos para inspección posterior.

En la verificación reportada, la fila de DLQ fue **`id=29`, `attempt=4`**: tres reintentos después del intento inicial. La fila se cita aquí de forma resumida; no se incluyen payloads ni secretos.

## Observación de latencia

Con warm-up desactivado, el primer POST observado (cold) tardó **745,69 ms** en total, de los cuales **602,38 ms** correspondieron a la encolación. Los cuatro POST posteriores (warm) quedaron entre **6,47 y 20,26 ms**. Es una observación de esa ejecución, no un benchmark controlado ni una garantía de latencia. Señala que el arranque/conexión inicial aporta coste perceptible y que una medición de producción debería registrar por separado aceptación, cola y duración del worker.

## Decisiones y límites

- Guardar el archivo en volumen compartido y publicar solo `file_path`/`upload_id` mantiene livianos los mensajes de Redis y evita duplicar CSV en el broker.
- Separar API y worker permite que el tiempo del análisis no bloquee el proceso HTTP.
- Redis usa `noeviction`; no se presenta como sustituto de persistencia de negocio ni de la DLQ PostgreSQL.
- La política de retries es acotada y usa 1/2/4 segundos; no se configuró una política de reintento infinita.
- La DLQ conserva fallos agotados para diagnóstico. No se añadió una herramienta de replay o una pantalla de backoffice para reprocesarlos.
- Flower facilita observación operativa en `:5555`; no es un dashboard de negocio ni sustituye alertas de producción.
- No se modificó el frontend en `uis/`, no se cambió el contrato del analizador compartido y no se incluyeron migraciones históricas.
- La observación cold/warm no demuestra una mejora causal cuantificada. No se afirma un SLA, despliegue productivo, ni ejecución automática de tareas programadas.

## Verificación registrada

- Suite API: **103 passed, 0 failed, 10 warnings**.
- Flower respondió HTTP 200 en la comprobación operativa.
- Los logs del worker mostraron reintentos con countdown de 1, 2 y 4 segundos y el fallo final de la tarea de prueba.
- La tarea de prueba agotada quedó registrada en DLQ con `id=29`, `attempt=4`.
- La rama `feat/dev-55-async-tasks-celery` quedó mergeada en `main`; commit de implementación `c05ae8a59c89dbd0ad33e334d621ccb368f3cf35`.

Estas cifras describen la ejecución registrada para DEV-55; los warnings no se presentan como fallos.

## Aprendizajes concretos

- Aceptar un trabajo no significa haber terminado su procesamiento; API y worker tienen estados y tiempos diferentes.
- En una cola conviene enviar identificadores/referencias, no objetos grandes como el CSV entero.
- Los reintentos necesitan límite, backoff y un destino observable para el fallo definitivo.
- La DLQ conserva contexto operativo para investigar, pero no recupera por sí sola una tarea ni garantiza que se reprocesará.
- Una medición cold puede reflejar inicialización y conexiones además del coste funcional; hay que separar esas fases antes de optimizar.
- Flower muestra actividad de Celery, mientras la suite de pruebas comprueba contratos de software: ambas evidencias responden preguntas distintas.

## Glosario breve

- **Broker:** servicio que transporta mensajes entre quien publica una tarea y los workers.
- **Backend de resultados:** almacenamiento que Celery puede consultar para el estado/resultado de una tarea.
- **Countdown:** tiempo de espera solicitado antes de un reintento.
- **Noeviction:** política de Redis que devuelve error al alcanzar el límite de memoria en vez de expulsar claves según una política de eviction.
- **PostgreSQL:** base relacional usada para persistir la DLQ.

## Cierre

DEV-55 desacopla la recepción HTTP del análisis de CSV: FastAPI acepta y encola, Celery ejecuta en un worker independiente, Redis transporta referencias ligeras y PostgreSQL conserva los fallos agotados. Flower permite inspeccionar la actividad. El diseño incorpora backoff acotado y hace explícito el coste observado del primer arranque frente a las peticiones warm, sin convertir esa muestra en una promesa de rendimiento.
