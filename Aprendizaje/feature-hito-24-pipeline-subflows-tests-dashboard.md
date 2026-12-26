# Hito 24, Parte 3 — Subflows, pruebas unitarias y dashboard

**PR:** [#1](https://github.com/4GeeksAcademy/alvaroferrufino-monorepo-trackflow/pull/1) — integrado en `main`
**Commit:** `fed8f101beafa37897d471b56708186b4bfcd1e2`
**Rama de implementación:** `feat/hito-24-subflows-tests-dashboard`

## Objetivo de esta parte

La Parte 2 dejó el pipeline semanal de desempeño de negocio implementado. La Parte 3 organiza su recorrido con Prefect subflows, añade pruebas pequeñas para las transformaciones en memoria y ofrece los resultados mediante el backoffice. El informe sigue siendo distinto del análisis técnico de telemetría: resume indicadores de negocio por almacén, cliente y semana.

## 1. Subflows en `data/pipelines/pipeline.py`

Un **flow** representa un recorrido de trabajo y un **subflow** es otro flow que se invoca desde uno superior para separar una responsabilidad. En esta entrega el pipeline organiza la extracción, transformación y carga, y las coordina desde el flow principal.

Esta división ayuda a leer el código como una secuencia: obtener eventos elegibles, convertirlos en agregados del reporte y guardar el resultado en el área de reporting. No significa que la fuente se modifique: `public.telemetry_events` continúa como origen de solo lectura y append-only. Las tablas de resultados y ejecuciones pertenecen al espacio separado `reporting`.

## 2. Seis pruebas unitarias en memoria

`tests/pipelines/test_pipeline.py` contiene seis pruebas unitarias que trabajan con datos de prueba en memoria, sin necesitar insertar esos fixtures en la tabla real de telemetría. Cubren cálculos de KPI, entradas inválidas y el caso donde no existe denominador para calcular una tasa.

La tasa de discrepancia se calcula como discrepancias divididas por órdenes outbound; si no hay órdenes outbound, la tasa resulta cero para evitar una división por cero. Estas pruebas enfocadas verifican la transformación aislada, pero no reemplazan una prueba de integración contra PostgreSQL/Supabase.

**Resultado registrado:** `6 passed` con `.venv/bin/python -m pytest -q tests/pipelines/test_pipeline.py`.

## 3. Dashboard de reporting

El backoffice en `uis/backoffice/` incorpora una vista del reporte semanal de desempeño de almacenes y clientes, junto con los recursos de presentación y carga de datos correspondientes. El dashboard permite consultar los agregados preparados por el pipeline; no cambia la fuente de telemetría ni sustituye las reglas del backend.

## Uso temporal del script de demostración

Durante la demostración se usó temporalmente `scripts/seed_weekly_report_demo.py` para aportar eventos de ejemplo al flujo. La tabla de telemetría es append-only: sus eventos fuente no se borran ni se sobrescriben. La limpieza de la demostración se limitó a los agregados de reporting creados para esa prueba; los eventos fuente permanecieron en la tabla. El script de demostración no forma parte de los dos archivos documentales de esta nota.

## Límites y cambios fuera de alcance

- `services/telemetry/analysis.py` y la migración de `telemetry_events` permanecieron intactos respecto de la base.
- No se hicieron mejoras extra de diseño aparte de los entregables de subflows, pruebas unitarias y dashboard.
- Las seis pruebas unitarias demuestran comportamientos de transformación con datos en memoria; no certifican por sí solas la integración con una base real.

## Idea para recordar

Separar un pipeline en subflows hace visible qué responsabilidad cumple cada etapa. Las pruebas en memoria permiten revisar cálculos sin escribir en un registro append-only, y el dashboard presenta los resultados sin convertir la fuente analítica en un lugar editable.
