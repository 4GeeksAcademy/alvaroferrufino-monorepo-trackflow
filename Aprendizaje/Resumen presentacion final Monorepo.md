# Resumen presentación final — Monorepo Trackflow

> Resumen ejecutivo de los proyectos registrados en el historial del monorepo. Cada rama tiene su propia nota ampliada en esta carpeta. El alcance se limita a lo acreditado por el historial/documentación; cuando no consta una prueba, no se presenta como ejecutada.

## Mapa general del monorepo

```text
Personas usuarias / equipo
       |                         |
       v                         v
[UIS: website, backoffice]   [CLI / agentes / herramientas]
       |                         |
       +----------+--------------+
		  v
	   [API FastAPI]
	  /      |       \\
	 v       v        v
 [Autenticación] [Inventario] [Incidencias / proveedores]
	 |       |        |
	 +-------+--------+
		 v
       [Persistencia configurada]

[Paquetes compartidos: modelos, analizador y utilidades]
	^                     |
	+---- reutilizados por aplicaciones y API

[Docker Compose] conecta los servicios locales;
[documentación, pruebas y memoria] orientan y revisan el trabajo.
```

**Cómo leerlo:** las pantallas, la consola y otras herramientas son distintas maneras de pedir trabajo. La API reúne operaciones del servidor; algunos módulos compartidos evitan repetir lógica. La persistencia guarda datos. Docker Compose organiza ciertos servicios, mientras documentación y pruebas ayudan a explicar y revisar el sistema. Es un mapa general del monorepo, no una promesa de que todas las ramas estén desplegadas juntas ni de que cada detalle histórico coincida con el código actual.

## Guion de diapositiva por rama

Cada sección incluye cuatro puntos reutilizables para una diapositiva: **problema**, **construcción**, **resultado/impacto** y **aprendizaje**. El impacto se describe como propósito o efecto esperado cuando no hay medición o ejecución acreditada.

## Rama `docs/auth-01-pr-review` — Documentación de verificación AUTH-01

Se documentó la verificación de AUTH-01 separando revisión e implementación. La nota organiza el alcance, la evidencia disponible y lo que no puede concluirse; no añade autenticación ni afirma que la revisión equivalga a una certificación o a una ejecución de pruebas.

- **Problema:** explicar una revisión de autenticación sin confundirla con el código ni exagerar lo comprobado.
- **Construcción:** nota de verificación AUTH-01 que registra alcance y evidencia.
- **Impacto/resultado:** deja una referencia para entender la revisión; no acredita una certificación o ejecución.
- **Aprendizaje:** documentar qué se comprobó también exige documentar qué no.

**Nota didáctica:** [docs-auth-01-pr-review.md](docs-auth-01-pr-review.md)

---

## Rama `feat/backend-architecture-proposal` — Propuesta de arquitectura backend

Se incorporó una propuesta de arquitectura backend como plano para conversar sobre la organización futura del sistema. Su valor está en hacer explícitas decisiones y alternativas antes de programar; la propuesta no demuestra que los servicios descritos estén implementados o desplegados.

- **Problema:** decidir cómo ordenar un backend antes de construirlo.
- **Construcción:** documento de propuesta arquitectónica.
- **Impacto/resultado:** ofrece un plano común de conversación, no un sistema desplegado.
- **Aprendizaje:** distinguir una propuesta del código que finalmente se implementa.

**Nota didáctica:** [feat-backend-architecture-proposal.md](feat-backend-architecture-proposal.md)

---

## Rama `feat/hito-1-trackflow` — Integración de Hito 1 en el monorepo

Se integró el proyecto Hito 1 en la carpeta `hito-1-trackflow/` y la estructura común de Trackflow. La rama registra una labor de organización e incorporación al monorepo; por sí sola no garantiza que todas las funciones de la entrega anterior se hayan revalidado tras integrarla.

- **Problema:** reunir una entrega previa con los demás proyectos del repositorio.
- **Construcción:** incorporación de Hito 1 a `hito-1-trackflow/` dentro del monorepo.
- **Impacto/resultado:** el código queda bajo una estructura común; no se infiere una revalidación completa.
- **Aprendizaje:** integrar código y demostrar que sigue funcionando son tareas distintas.

**Nota didáctica:** [feat-hito-1-trackflow.md](feat-hito-1-trackflow.md)

---

## Rama `feat/hito-5-inventory-backoffice` — Interfaz administrativa de inventario

Se implementó una pantalla administrativa de inventario en `uis/backoffice/`, con pruebas asociadas. El flujo permite al personal gestionar la información desde la interfaz y la API relacionada, sin operar directamente sobre la base de datos. El historial confirma que se añadieron pruebas, no su ejecución ni resultado para esta rama.

- **Problema:** gestionar inventario sin editar directamente los datos almacenados.
- **Construcción:** interfaz de backoffice y pruebas asociadas.
- **Impacto/resultado:** ofrece al personal una pantalla para trabajar con inventario; no se atribuye resultado de tests no observado.
- **Aprendizaje:** una interfaz debe apoyarse en reglas del servidor y casos de prueba.

**Nota didáctica:** [feat-hito-5-inventory-backoffice.md](feat-hito-5-inventory-backoffice.md)

---

## Rama `feat/incident-analyzer-briefing` — Ajustes y briefing del analizador de incidencias

Se alinearon el parser y sus validaciones con los archivos CSV de ejemplo, sus rutas y las instrucciones del briefing; también se actualizaron pruebas de API. El objetivo es que formato, ejemplos y contrato esperado cuenten la misma historia. El commit acredita los cambios, pero no se atribuye una ejecución reciente de las pruebas.

- **Problema:** discrepancias entre el lector de archivos, sus ejemplos y las instrucciones.
- **Construcción:** ajustes de validación/parser, referencias de CSV, briefing y pruebas de API.
- **Impacto/resultado:** documentación y ejemplos quedan orientados a un mismo contrato; sin afirmar ejecución de pruebas.
- **Aprendizaje:** las rutas y ejemplos también son parte de la experiencia de uso.

**Nota didáctica:** [feat-incident-analyzer-briefing.md](feat-incident-analyzer-briefing.md)

---

## Rama `feat/incident-analyzer` — Analizador de incidencias

Se incorporó un analizador de incidencias accesible desde CLI (herramienta de consola), API y backoffice. Así, una persona puede usar una pantalla, otro programa puede integrarse por API y el equipo puede ejecutar tareas desde consola. La nota distingue estos puntos de entrada sin inventar puertos ni asegurar despliegues o pruebas no documentadas.

- **Problema:** convertir registros de incidencias en información revisada y resumida.
- **Construcción:** analizador con uso desde consola, API y backoffice; el paquete actual separa lectura, métricas y exportación.
- **Impacto/resultado:** distintas personas y programas pueden acceder al análisis; sin puerto o despliegue acreditado.
- **Aprendizaje:** separar lógica común de las formas de entrada evita duplicar cálculos.

**Nota didáctica:** [feat-incident-analyzer.md](feat-incident-analyzer.md)

---

## Rama `feat/infra-40-docker-monorepo` — Ticket #infra-40 — Infraestructura Docker para Trackflow

Separación de website, backoffice, API y tracker en servicios Docker diferenciados; puertos locales 3000, 3001, 3002/3003 interno y 8000. Validación reportada en la sesión: 31 pruebas backoffice aprobadas y endpoints web respondiendo. VPS fuera del alcance.

- **Problema:** evitar que el arranque de las interfaces principales dependa del tracker y ordenar servicios locales.
- **Construcción:** servicios Compose, proxies y puertas separadas para website, backoffice, tracker y API.
- **Impacto/resultado:** se reportaron páginas respondiendo y 31 pruebas de backoffice aprobadas; no se desplegó en VPS.
- **Aprendizaje:** separar procesos y puertos facilita entender quién recibe cada solicitud.

**Nota didáctica:** [feat-infra-40-docker-monorepo.md](feat-infra-40-docker-monorepo.md)

---

## Rama `feat/inventory-orm-dual-db` — API de inventario con SQLModel

Se añadieron endpoints de inventario en FastAPI apoyados por SQLModel, que conecta los modelos de datos del programa con la persistencia. La rama no se resume como prueba de dos motores solo por llamarse `dual-db`: los motores concretos y su validación requieren evidencia en código y pruebas. No se afirma puerto nuevo ni ejecución de tests.

- **Problema:** ofrecer operaciones estructuradas para consultar artículos y movimientos de existencias.
- **Construcción:** rutas, modelos/esquemas y servicio de inventario con SQLModel.
- **Impacto/resultado:** la API puede representar productos y movimientos; no se da por validado soporte de dos motores.
- **Aprendizaje:** validar entradas y probar persistencia son responsabilidades distintas.

**Nota didáctica:** [feat-inventory-orm-dual-db.md](feat-inventory-orm-dual-db.md)

---

## Rama `feat/suppliers-directory-tinydb` — Directorio de proveedores con TinyDB

Se añadió un directorio de proveedores que usa TinyDB, una base ligera que guarda documentos en archivos en vez de requerir un servidor de base de datos independiente. El diagrama de la nota explica el flujo entre consulta, directorio y almacenamiento; no atribuye un puerto ni un despliegue independiente.

- **Problema:** mantener fichas de proveedores en un lugar común.
- **Construcción:** directorio/API y almacenamiento TinyDB basado en archivo.
- **Impacto/resultado:** ofrece una vía sencilla para gestionar registros; escala y despliegue no se presuponen.
- **Aprendizaje:** una base en archivo reduce operación, pero tiene límites que deben evaluarse.

**Nota didáctica:** [feat-suppliers-directory-tinydb.md](feat-suppliers-directory-tinydb.md)

---

## Rama `feature/agent-memory-bank` — Contexto, gobernanza y memoria para agentes

Se incorporaron contexto de TrackFlow, reglas de gobernanza, memoria de proyecto y reglas `.agents`. En conjunto funcionan como carpeta de bienvenida, normas y cuaderno de decisiones para agentes y colaboradores, ayudándoles a retomar trabajo con información compartida. Son documentos de apoyo, no servicios ejecutables.

- **Problema:** perder contexto y repetir instrucciones entre sesiones y colaboradores.
- **Construcción:** documentos de contexto, reglas, memoria y guías de trabajo.
- **Impacto/resultado:** proporciona referencias compartidas; no garantiza que toda herramienta las aplique automáticamente.
- **Aprendizaje:** una regla escrita orienta, pero debe cargarse, mantenerse y verificarse.

**Nota didáctica:** [feature-agent-memory-bank.md](feature-agent-memory-bank.md)

---

## Rama `feature/auth-api` — Autenticación JWT en API (AUTH-01)

Se incorporó autenticación JWT y protección de rutas en la API: el servidor recibe un token firmado, comprueba su validez y permite o deniega la petición protegida. La nota explica el pase digital sin exponer secretos; el commit confirma la implementación registrada, no una sesión real probada en esta revisión.

- **Problema:** limitar el acceso a operaciones protegidas de la API.
- **Construcción:** verificación de tokens JWT y protección de rutas.
- **Impacto/resultado:** la API dispone de una comprobación de credencial en el servidor; no se declara acceso real probado aquí.
- **Aprendizaje:** la interfaz no sustituye la autorización del backend.

**Nota didáctica:** [feature-auth-api.md](feature-auth-api.md)

---

## Rama `feature/auth-frontend` — Flujos de autenticación en el cliente (AUTH-02)

Se implementaron flujos de autenticación del cliente y vistas protegidas, además de integraciones de flujo del tracker registradas en commits relacionados. La interfaz puede orientar la navegación y ocultar vistas; la API sigue siendo quien autoriza realmente los datos. No se afirma un puerto o validación de producción.

- **Problema:** guiar el inicio de sesión y la navegación hacia pantallas que requieren sesión.
- **Construcción:** pantallas y guardas de navegación del cliente, incluidos flujos del tracker registrados.
- **Impacto/resultado:** mejora la experiencia de acceso; los datos siguen dependiendo de autorización del servidor.
- **Aprendizaje:** ocultar una pantalla no protege por sí solo la información.

**Nota didáctica:** [feature-auth-frontend.md](feature-auth-frontend.md)

---

## Rama `feature/bulletproof-tests` — Pruebas adicionales de regresión

Se añadieron pruebas unitarias para AUTH-088, API-042 y FE-019, y se documentó el enfoque en `TESTING.md`. Cada prueba conserva una expectativa concreta para detectar si cambios futuros alteran esos casos; el historial de cambios no demuestra por sí solo que la suite se ejecutara o aprobara.

- **Problema:** detectar que cambios posteriores rompan comportamientos ya esperados.
- **Construcción:** casos unitarios para AUTH-088, API-042 y FE-019 y guía en `TESTING.md`.
- **Impacto/resultado:** deja protecciones automatizables para esos escenarios; no se presume ejecución.
- **Aprendizaje:** la presencia de una prueba no equivale a un resultado verde.

**Nota didáctica:** [feature-bulletproof-tests.md](feature-bulletproof-tests.md)

---

## Rama `feature/error-handling-audit` — Auditoría de errores y diagnósticos seguros

Se mejoró el manejo de errores y los diagnósticos seguros, y se ajustó el mensaje genérico de error CSV al contrato esperado por las pruebas. El flujo busca informar a quien usa el sistema sin revelar detalles internos innecesarios. No se afirma cobertura de todos los errores ni una ejecución de pruebas no acreditada.

- **Problema:** los fallos pueden confundir a la persona usuaria o exponer detalles internos.
- **Construcción:** ajustes de diagnóstico y manejo de errores en varias áreas, más alineación del mensaje CSV.
- **Impacto/resultado:** mensajes más controlados en el alcance tocado; no representa cobertura universal.
- **Aprendizaje:** el texto visible también es un contrato y puede probarse.

**Nota didáctica:** [feature-error-handling-audit.md](feature-error-handling-audit.md)

---

## Rama `feature/hito-2-domain-models` — Modelos y utilidades de dominio (Hito 2)

Se añadieron modelos TypeScript y utilidades compartidas de validación, colecciones, búsqueda (incluida búsqueda binaria) y transformaciones, además de un chequeo de tipos. Estas piezas ayudan a que las partes consumidoras trabajen con datos coherentes. El proyecto es una librería, no un servicio con puerto; la nota separa commits de una ejecución de validaciones.

- **Problema:** duplicar reglas y operaciones comunes sobre datos del dominio.
- **Construcción:** modelos y funciones reutilizables en el paquete compartido.
- **Impacto/resultado:** consumidores pueden compartir validación, búsqueda y transformación; sin puerto de red propio.
- **Aprendizaje:** los tipos ordenan el código, pero no sustituyen pruebas de comportamiento.

**Nota didáctica:** [feature-hito-2-domain-models.md](feature-hito-2-domain-models.md)

---

## Rama `feature/incident-manager` — Gestor central de incidencias y datos iniciales

Se añadió un gestor central de incidencias y una semilla de datos iniciales. El gestor ofrece un lugar común para operaciones relacionadas y la semilla prepara registros conocidos para el entorno previsto. El historial confirma el cambio registrado, pero no que la semilla se haya ejecutado.

- **Problema:** aplicar reglas consistentes a incidencias y preparar datos iniciales.
- **Construcción:** gestor central y mecanismo de semilla.
- **Impacto/resultado:** aporta un punto común y un inicio reproducible si se ejecuta; no se afirma ejecución de seed.
- **Aprendizaje:** preparar datos y ejecutar esa preparación son hechos distintos.

**Nota didáctica:** [feature-incident-manager.md](feature-incident-manager.md)

---

## Rama `feature/password-reset` — Recuperación y cambio de contraseña (AUTH-03)

Se implementaron los flujos AUTH-03 para recuperación y cambio de contraseña. La persona inicia el proceso, atraviesa las verificaciones previstas y cambia la contraseña; la nota evita inventar el canal de entrega o afirmar envíos exitosos. También recalca límites de abuso y privacidad de la cuenta.

- **Problema:** permitir recuperar acceso o cambiar credenciales con recorridos apropiados.
- **Construcción:** servicio, almacenamiento, rutas, modelos, pruebas y pantallas del tracker.
- **Impacto/resultado:** existen flujos distintos para quien no puede entrar y quien ya tiene sesión; no se afirma correo entregado ni tests aprobados.
- **Aprendizaje:** el backend debe verificar la operación, no confiar solo en el formulario.

**Nota didáctica:** [feature-password-reset.md](feature-password-reset.md)

---

## Rama `chore/auth-01-audit-pr` — Auditoría y ajustes de autenticación AUTH-01

Se atendieron hallazgos de auditoría AUTH-01 y se actualizaron documentación y pruebas asociadas. La auditoría convirtió observaciones en ajustes trazables; no equivale a una certificación externa y el historial consultado no confirma que las pruebas se ejecutaran o aprobaran.

- **Problema:** responder de forma rastreable a hallazgos de la revisión de autenticación.
- **Construcción:** ajustes AUTH-01 más actualización de documentación y pruebas.
- **Impacto/resultado:** deja los hallazgos atendidos en el historial; no prueba certificación ni ejecución de tests.
- **Aprendizaje:** auditoría y prueba automatizada aportan evidencias diferentes.

**Nota didáctica:** [chore-auth-01-audit-pr.md](chore-auth-01-audit-pr.md)

---

## Rama `feature/hito-3-talent-pipeline-tracker` — Hito 3: Flujo de seguimiento de talento

Se desarrollaron el listado y filtros de candidatos, la actualización visual de etapas, formularios y persistencia local mediante IndexedDB. El commit de cierre registra pruebas E2E (recorridos automatizados de extremo a extremo) como aprobadas; ese resultado se conserva como evidencia histórica y no como una ejecución nueva. IndexedDB no implica sincronización con servidor.

- **Problema:** seguir candidatos y conservar información del flujo de selección en la interfaz.
- **Construcción:** listado, filtros, etapas, formularios y almacenamiento local del navegador.
- **Impacto/resultado:** el commit de cierre reporta pruebas E2E aprobadas; no se atribuye sincronización remota.
- **Aprendizaje:** persistencia local y almacenamiento de servidor son cosas distintas.

**Nota didáctica:** [feature-hito-3-talent-pipeline-tracker.md](feature-hito-3-talent-pipeline-tracker.md)

---

## Rama `feature/caching-optimisation` — Caché TTL y optimización de carga

Se optimizaron lecturas seleccionadas de FastAPI mediante una caché con expiración e invalidación tras escrituras, y se añadieron mediciones de duración por solicitud. En Next.js se difirieron dos componentes secundarios y se memoizó el filtrado del pipeline. El PR #21 se mergeó en `main`. El informe registra las decisiones para 39 operaciones; el coste/frecuencia son estimaciones cualitativas y la medición local no constituye una comparación controlada de speedup.

- **Problema:** evitar recomputación repetida en lecturas agregadas/listados y no cargar módulos de interfaz antes de necesitarlos, sin ignorar privacidad ni frescura.
- **Construcción:** middleware `api.timing`, `TTLCache` para `GET /records` (15 s, clave con usuario y filtros) y `GET /api/incidents/summary` (30 s, agregados), invalidación tras escrituras; Lazy Loading de `CandidateForm` y `NotesPanel`, más `useMemo` para `applications`.
- **Impacto/resultado:** se añadieron pruebas backend y frontend y el PR #21 quedó integrado en `main`; no se presenta la muestra de TestClient como mejora cuantitativa demostrada. La caché in-process no coordina invalidaciones entre workers.
- **Aprendizaje:** TTL, clave e invalidación forman una sola decisión; optimizar sin medir y aislar datos puede cambiar el coste por riesgos de consistencia o privacidad.

**Nota didáctica:** [feature-caching-optimisation.md](feature-caching-optimisation.md)

---

## Rama `docs/telemetry-design-plan` — Diseño de telemetría para TrackFlow

Se definió un catálogo de telemetría para describir qué señales operativas convendría recoger, con qué campos y desde qué capa del monorepo. El diseño incluye 21 eventos, esquemas Draft-07 y reglas de privacidad, y quedó integrado en `main` mediante el PR #22. No se añadió instrumentación a la aplicación ni se afirma que los eventos se emitan en producción.

- **Problema:** faltaba un contrato común para medir operaciones útiles sin copiar datos sensibles ni confundir dimensiones de distintos dominios.
- **Construcción:** `docs/telemetry/telemetry-plan.md` y `docs/telemetry/event-schemas.json`; catálogo de 21 eventos (5 `mandatory` y 16 `identified_opportunity`), Event Envelope, allowlists cerradas y mapa futuro para backend/API, middleware y frontend/backoffice.
- **Impacto/resultado:** el diseño documental se fusionó en `main` por PR #22 (`ea4fdf6`); la validación Draft-07 y la paridad de eventos se reportaron correctas. No equivale a emisores, transporte o paneles desplegados.
- **Aprendizaje:** un contrato de telemetría debe definir semántica, privacidad y entrega antes de instrumentar; país de proveedor y ubicación de almacén son dimensiones separadas.

**Nota didáctica:** [plan-diseno-telemetria-trackflow.md](plan-diseno-telemetria-trackflow.md)

---

## Rama `feat/telemetry-event-capture` — Captura de eventos de telemetría

Se conectó el diseño de telemetría con productores de interfaz e inventario, un servicio JavaScript para formar y agrupar eventos, y un intake FastAPI que valida y persiste en un outbox SQL. El contrato define 23 tipos (21 base más `web_vital_measured` y `session_expired`); el catálogo no implica que todos tengan productor.

- **Problema:** faltaba llevar el contrato a flujos operativos reales sin capturar propiedades arbitrarias ni depender de que el destino analítico estuviera disponible.
- **Construcción:** `POST /telemetry/events` valida, deduplica por `eventId` y persiste; `TelemetryOutbox` conserva estado de entrega. `window.TrackFlowTelemetry.track()` aplica allowlists, agrupa hasta 20 eventos o 10 segundos, reintenta envíos y usa `sendBeacon` al salir de la página. Un worker separado permite reintentos periódicos del outbox.
- **Impacto/resultado:** se conectaron los cinco eventos `mandatory` de inventario y productores de login, sesión, navegación, errores, API y Web Vitals. El forwarding externo es opcional; tras 8 intentos fallidos el evento pasa a `dead_letter`. El PR #23 (`6f9afda`) reportó 36 pruebas frontend y 68 backend más 12 subtests aprobados; no acredita dashboards ni entrega garantizada al destino.
- **Aprendizaje:** el contrato, los productores, la persistencia y el forwarding son capas distintas; outbox y deduplicación permiten reintentar sin presentar el envío best-effort del navegador como entrega durable.

**Nota didáctica:** [feat-telemetry-event-capture.md](feat-telemetry-event-capture.md)

---

## Rama `feat/telemetry-event-storage` — Almacenamiento de eventos de telemetría

Se añadió `public.telemetry_events` en Supabase para guardar una fila por evento recibido por `POST /telemetry/events`. El endpoint valida cada elemento del lote de forma independiente, persiste los válidos en una sola inserción masiva y responde con los contadores `received`, `stored` y `rejected`. La tabla conserva ocho columnas, limita `tags` con allowlists y bloquea modificaciones y borrados para los roles de aplicación.

- **Problema:** el intake anterior guardaba eventos en el outbox para reintentos, pero no ofrecía una tabla dedicada a los lotes HTTP aceptados.
- **Construcción:** migraciones SQL, tabla con índices B-tree y GIN, RLS forzado, restricción `service = 'trackflow-api'` y permisos append-only. Se mantuvo `TelemetryEvent` y el frontend sin cambios; los publicadores internos siguen usando `TelemetryOutbox`.
- **Impacto/resultado:** la suite API aprobó 85 pruebas y las pruebas de cliente/proxy 15. Un lote mixto real respondió `{"received":2,"stored":1,"rejected":1}`; se verificó en Supabase que se guardó el válido y no el inválido. No demuestra dashboards ni cambia el flujo interno del outbox.
- **Aprendizaje:** una allowlist limita los datos aceptados, la validación por elemento aísla errores y una inserción masiva reduce operaciones; RLS y los permisos limitan quién puede actuar sobre la tabla.

**Nota didáctica:** [feat-telemetry-event-storage.md](feat-telemetry-event-storage.md)

---

## Rama `feat/telemetry-report-endpoint` — Reporte técnico de telemetría

Se añadió un reporte que agrupa eventos guardados por día, tipo técnico y medición Web Vitals; Pandas realiza los resúmenes y FastAPI los entrega con una caché en memoria de 60 segundos. El backoffice muestra las tablas en `/telemetry/`, mediante `/api/telemetry/report`, ruta que el proxy traduce a `/telemetry/report`. Se omitió `auth_failure_rate`: los datos disponibles no permiten distinguir de forma fiable inicios de sesión correctos y fallidos. El alcance es técnico, no de negocio ni de evaluación de personas.

- **Problema:** consultar señales operativas sin revisar manualmente cada evento ni recalcular los mismos agregados en cada solicitud.
- **Construcción:** pipeline Pandas para eventos por día, tipos técnicos y promedio/muestras de Web Vitals; endpoint con TTL de 60 s; vista del backoffice y ruta compatible con la traducción general de `proxy-server.js`.
- **Impacto/resultado:** se reportaron 11 pruebas de telemetría aprobadas y HTTP en vivo con 200 `MISS`/`HIT`, 400 para parámetros inválidos y 200 `HIT` a través del proxy; revisión manual aprobada. Commit `79bbed5` enviado a `origin/feat/telemetry-report-endpoint`; al redactar, el PR no se había abierto automáticamente.
- **Aprendizaje:** una métrica debe reflejar los eventos realmente disponibles; una caché acelera lecturas repetidas, pero puede mostrar datos hasta 60 segundos antiguos y no coordina procesos distintos.

**Nota didáctica:** [feature-telemetry-report-endpoint.md](feature-telemetry-report-endpoint.md)

---

## Hito 23 — Parte 1: Diseño del Pipeline de Desempeño de Negocio

Se diseñó `data/pipelines/PIPELINE_DESIGN.md` para el **Weekly Warehouse & Client Performance Report**, un informe semanal por almacén y cliente, preparado para los lunes en UTC y dirigido a Thomas (CEO) y Ana (Head of Warehouse Operations). La frecuencia de stockouts también ofrece una señal temprana útil para Miguel. Es un diseño; no supone que el pipeline esté implementado.

- **Indicadores:** Inbound Volume, Outbound Throughput, Stockout Frequency y Discrepancy Rate.
- **Eventos fuente:** `inbound_order_created`, `outbound_order_created`, `stock_threshold_triggered` e `inventory_discrepancy_detected`, leídos de `public.telemetry_events` sin modificarla.
- **Destino y fiabilidad:** resultados en el esquema separado `reporting`, con `upsert` por `(warehouse, client_id, week_start)` para recalcular sin duplicar. El diseño incluye reintentos, checkpoints, auditoría con `run_id` y coordinación entre ejecuciones concurrentes.
- **Siguiente paso:** Parte 2, implementar la extracción, transformación, carga y persistencia de ejecuciones; más adelante se podrá añadir la orquestación con Prefect y subflows según el alcance de la Parte 3.

**Nota didáctica:** [feat-hito-23-pipeline-design.md](feat-hito-23-pipeline-design.md)

---

## Hito 24 — Parte 2: Pipeline resiliente de desempeño de negocio (PR #27)

Se implementó el **Weekly Warehouse & Client Performance Report** como flow de Prefect 3. El pipeline lee de forma acotada y de solo lectura cuatro tipos de eventos de `public.telemetry_events`, agrupa por almacén, cliente y semana ISO UTC, y escribe los agregados y la auditoría en el esquema separado `reporting`. La transformación usa caché por hash de entrada con expiración de una hora; el diagnóstico es opcional y no bloquea la carga. La persistencia usa `ON CONFLICT ... DO UPDATE` por `(warehouse, client_id, week_start)`, sin `DELETE` previo por ventana.

- **Alcance:** nueva orquestación y core de extracción/transformación/carga, API de reporting, migración SQL y cobertura de pruebas. `GET /telemetry/report` y el análisis técnico de telemetría quedaron intactos.
- **Endpoints:** `GET /reporting/weekly-warehouse-client-performance`, `GET /reporting/pipeline-runs/latest` y `POST /reporting/pipeline-runs` (202 Accepted). La ruta POST permite disparar una ejecución manual; requiere considerar sus escrituras en `reporting`.
- **Migración:** `services/api/migrations/20261216_001_create_business_reporting.sql` crea `reporting.weekly_warehouse_client_performance` y `reporting.pipeline_runs`, con unicidad de agregado, KPIs y metadatos de ejecución.
- **Validación:** 8/8 pruebas específicas y 103/103 pruebas totales aprobadas en las ejecuciones registradas; también se comprobó HTTP 200 para `/openapi.json` y los dos endpoints GET locales. La API quedó disponible en Swagger UI (`/docs`) para exploración del contrato; la verificación HTTP no ejecutó el POST contra una base real.
- **Entorno y límites:** `public.telemetry_events` tiene RLS y permisos append-only. No se insertaron ni borraron fixtures en esa fuente; la prueba de idempotencia usa SQLite aislado, no sustituye una integración con PostgreSQL/Supabase real. Las pruebas registraron warnings de deprecación SQLite y un error de logging de Prefect al cerrar su servidor temporal, aunque pytest terminó con código exitoso.
- **Historial:** PR #27, merge commit `1de24f6`; commit de implementación `9551034`.
- **Aprendizaje:** separar el origen inmutable del reporting permite recomputar semanas de forma segura; la clave única más upsert hace que un replay actualice los resultados, mientras la auditoría permite explicar cada ejecución.

**Nota didáctica:** [feat-hito-24-business-performance-pipeline.md](feat-hito-24-business-performance-pipeline.md)

---

## Hito 24 — Parte 3: Subflows, pruebas y dashboard

Se organizó `data/pipelines/pipeline.py` en subflows de extracción, transformación y carga; se añadieron seis pruebas unitarias en memoria en `tests/pipelines/test_pipeline.py` y una vista de reporting en `uis/backoffice/`. La demostración usó temporalmente `scripts/seed_weekly_report_demo.py`: se limpiaron los agregados demo, pero se respetaron los eventos fuente append-only. `services/telemetry/analysis.py` y la migración de `telemetry_events` quedaron intactos, y no se agregaron mejoras extra de diseño. PR #1, commit `fed8f101beafa37897d471b56708186b4bfcd1e2`, integrado en `main`.

**Nota didáctica:** [feature-hito-24-pipeline-subflows-tests-dashboard.md](feature-hito-24-pipeline-subflows-tests-dashboard.md)

---

## Rama `feat/dev-53-nightly-telemetry-job` — Exportación nocturna de telemetría (DEV-53)

Se añadió un CLI diario que exporta una fotografía de `public.telemetry_events`, registra estados en `public.job_runs` y lanza el pipeline semanal existente. El cron propuesto es `15 2 * * *` en UTC. La ejecución real usó el Session Pooler por el puerto 5432: el preflight detectó que el puerto 6543 era transaction pooling y no debía usarse para garantizar el advisory lock de sesión. La primera corrida terminó y la repetición informó `Already completed`; el CSV quedó local, sin seguimiento y fuera del commit.

- **Problema:** operar el export de telemetría de manera programada, observable y sin procesar dos veces un día ya completado.
- **Construcción:** `scripts/nightly_export.py`, runner de estados y advisory lock en `services/job_runner.py`, tabla e índice único parcial `public.job_runs`, además de política explícita para conexiones directas/session pooler y pruebas.
- **Impacto/resultado:** migración aplicada en la prueba real; una ejecución `completed` para `2026-12-26`, pipeline real con 4 eventos fuente, 2 filas de salida y 0 rechazadas; la segunda llamada no relanzó el pipeline. Suite completa: 128 aprobadas, 12 warnings y 15 subtests.
- **Aprendizaje:** el lock de sesión requiere afinidad de conexión; el transaction pooler en 6543 no equivale al Session Pooler en 5432. El CSV generado contiene campos identificadores y quedó fuera de Git.
- **Historial:** commit `a1620a6`, integrado en `main` por PR #2; merge commit `1865156`.

**Nota didáctica:** [feat-dev-53-nightly-telemetry-job.md](feat-dev-53-nightly-telemetry-job.md)

---

## Rama `feat/dev-55-async-tasks-celery` — Análisis asíncrono de incidencias (DEV-55)

Se desacopló la recepción HTTP del análisis de CSV: FastAPI guarda el archivo y encola una tarea Celery mediante Redis; el mensaje contiene referencias, no el CSV. Un worker separado procesa el análisis, aplica reintentos con backoff de 1, 2 y 4 segundos y persiste tareas agotadas en una DLQ de PostgreSQL. Flower permite observar workers y tareas en el puerto `:5555`. La rama `feat/dev-55-async-tasks-celery` quedó mergeada en `main`.

- **Problema:** no mantener abierta la petición HTTP mientras se procesa un análisis que puede tardar o necesitar reintentos.
- **Construcción:** endpoint `POST /api/incidents/analyze`, Celery worker, Redis como broker/backend con `noeviction`, persistencia de archivo compartida, DLQ PostgreSQL y Flower en `:5555`.
- **Impacto/resultado:** suite API **103 passed, 0 failed**; Flower respondió HTTP 200; la verificación registró una fila DLQ `id=29`, `attempt=4`. Con warm-up desactivado, el primer POST cold midió **745,69 ms** (602,38 ms hasta encolar) y los siguientes cuatro warm **6,47–20,26 ms**; es una observación, no un benchmark controlado ni un SLA.
- **Aprendizaje:** publicar referencias ligeras evita enviar archivos grandes por el broker; los retries deben ser acotados y terminar en un lugar observable. API, cola, worker y DLQ representan fases distintas del trabajo.
- **Historial:** rama `feat/dev-55-async-tasks-celery`, mergeada en `main`; commit de implementación `c05ae8a59c89dbd0ad33e334d621ccb368f3cf35`.

**Nota didáctica:** [feat-dev-55-async-tasks-celery.md](feat-dev-55-async-tasks-celery.md)

---

## Rama `feature/sales-forecast-model` — Hito 25: Predicción de ventas

Se prepara un experimento de regresión para estimar los ingresos mensuales consolidados de TrackFlow. El dataset oficial cubre 2016–2025 y se conserva sin cambios. El planteamiento separa cronológicamente 2016–2023 para entrenamiento y 2024–2025 para test, con lags y promedios móviles causales; las predicciones del test se generan recursivamente sin reutilizar los ingresos reales retenidos. Rutas: script `scripts/train_sales_forecast.py`, gráfico `artifacts/sales_forecast_test.png`, README técnico `scripts/README.sales-forecast.md` y pruebas `tests/pipelines/test_sales_forecast_split.py`; la ejecución usa semilla fija `random_state=42`.

- **Problema:** Thomas y Finanzas necesitan evaluar si el histórico mensual permite anticipar tendencias y estacionalidad antes de invertir en una solución ejecutiva mayor.
- **Construcción:** se eligió Random Forest frente a XGBoost por ser un conjunto de árboles fácil de explicar y mostrar a Finanzas la dispersión entre árboles. En la formulación inicial de niveles EUR, cuatro meses de test (noviembre/diciembre de 2024 y 2025) superaron el máximo train (`1,494,874.34 EUR`), que RF en niveles no puede extrapolar. Se mantuvo Random Forest (`random_state=42`) y se cambió el target a crecimiento interanual `revenue_t / revenue_(t-12) - 1`; se reconstruyen ingresos EUR con el valor del mismo mes del año anterior, train para 2024 y forecast previo para 2025. El forecast es recursivo y no consume ingresos reales test. P10–P90 representa dispersión entre árboles, no intervalo de confianza calibrado.
- **Impacto/resultado:** comparación en test, niveles antes vs. target YoY después: MSE `18,981,803,863.82` vs. `9,577,597,079.77 EUR²`; MSE normalizado `1.1248%` vs. `0.5675%`; RMSE/ingreso medio `10.6056%` vs. `7.5335%`; PSI `8.1568` vs. `2.6031`; Gini `0.8609` vs. `0.9190`; K2 `0.9888` vs. `0.9943`. La media real test fue `1,299,073.05 EUR`. El PSI mejoró, aunque sigue señalando discrepancia de distribución; mide real vs. predicho, **no mezcla geográfica US/España**. El test es un único bloque de dos años, no acredita rendimiento futuro.
- **Aprendizaje:** separar por tiempo y realimentar pronósticos —no observaciones futuras— evita fuga temporal; métricas complementarias ayudan a explicar aspectos distintos del error, pero no garantizan desempeño futuro.

**Nota didáctica:** [feature-sales-forecast-model.md](feature-sales-forecast-model.md)

El PR #4 de `feature/sales-forecast-model` quedó integrado en `main`. La implementación y las pruebas se registraron en `d74785a`; el dataset oficial, en el commit separado `223c8d3`. El punto 15 de la auditoría se cerró como discrepancia documentada entre el briefing y el CSV oficial, que se mantuvo sin alterar.

---

## Rama `feature/regression-model-eval` — Evaluación temporal del modelo de regresión

Se añadió una evaluación de origen móvil con cinco folds expansivos y doce meses de validación cada uno, además de pruebas cronológicas, una curva de aprendizaje y un reporte de negocio. La rama `feature/regression-model-eval`, commit `02617f0`, quedó integrada en `main` mediante el PR #5 (merge commit `99f252d`).

- **Alcance:** CV temporal de 2016–2023 con features `lag`/`rolling` reconstruidas causalmente por fold y pronóstico recursivo sin realimentar ingresos reales de validación. El holdout 2024–2025 se conserva fuera de la selección.
- **Métricas CV (media ± desviación estándar muestral):** MAE train `15.551,11 ± 3.486,28 EUR`; RMSE train `19.713,45 ± 4.711,42 EUR`; MAE validación `64.168,05 ± 11.608,42 EUR`; RMSE validación `76.763,51 ± 11.764,57 EUR`. El MSE YoY del holdout 2024–2025 se reporta como escala de referencia: `9.577.597.079,77 EUR²`.
- **Diagnóstico:** la validación mejora hasta el fold 3 y empeora en los folds 4–5, pero cada fold corresponde a otro año; no se puede atribuir el repunte únicamente al tamaño de entrenamiento. La brecha train/validación también compara errores fitted _one-step_ con forecasts recursivos, por lo que puede reflejar varianza, acumulación de error y deriva temporal, no solo sobreajuste.
- **Siguiente acción:** comparar `min_samples_leaf` 4 y 6 con el valor actual 2 dentro de CV histórica, con métrica _one-step_ consistente y score recursivo como medida operativa; no ajustar contra el holdout. MAE comunica el error típico en EUR y RMSE destaca errores grandes; ambos son simétricos, pues el briefing no define el coste relativo de sobreestimar frente a subestimar.
- **Validación registrada:** `uv run pytest` — 142 aprobadas y 12 avisos de deprecación SQLite/SQLAlchemy.

**Nota didáctica:** [feature-regression-model-eval.md](feature-regression-model-eval.md)
