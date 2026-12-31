# Hito — Evaluación de un modelo de regresión

**Rama:** `feature/regression-model-eval`  
**Commit de implementación:** `02617f0`  
**Integración:** PR #5, mergeado en `main` (merge commit `99f252d`).

## Objetivo

Medir cómo se comporta el pronóstico mensual de ingresos de TrackFlow cuando se simula el paso del tiempo. En una serie temporal no basta con separar filas al azar: para evaluar una predicción histórica, el modelo solo debe conocer los datos que habrían estado disponibles en esa fecha.

## Qué se construyó

- `scripts/evaluate_sales_forecast_cv.py`: evaluador reproducible que usa los ingresos consolidados de `data/raw/trackflow_sales.csv` y separa 2016–2023 en cinco folds temporales. En cada fold ajusta el Random Forest con el periodo previo, calcula errores de entrenamiento y pronostica los siguientes doce meses.
- `tests/pipelines/test_sales_forecast_cv.py`: pruebas que comprueban que los folds son cronológicos, que cada validación dura doce meses, que los periodos no se solapan y que el conjunto de entrenamiento crece. También verifica que los índices se correspondan con meses en orden creciente.
- `data/eval/learning_curve.png`: gráfica de RMSE de entrenamiento y validación futura frente al tamaño cronológico del entrenamiento.
- `data/eval/evaluation_report.md`: resultados por fold, promedios, explicación de las métricas, límites de interpretación y una acción correctiva propuesta.

Ambas formas de invocación del evaluador se verificaron: `uv run python scripts/evaluate_sales_forecast_cv.py` y `uv run python -m scripts.evaluate_sales_forecast_cv`. La suite completa terminó con **142 pruebas aprobadas y 12 avisos de deprecación** de adaptadores de fecha/hora de SQLite/SQLAlchemy.

## Cómo funciona la validación

`TimeSeriesSplit` genera cinco ventanas expansivas: cada fold posterior conserva el entrenamiento anterior y añade meses más recientes; la validación es siempre el bloque siguiente de doce meses. Así se simula una evaluación de origen móvil y se respeta el orden temporal. Los 96 meses de 2016–2023 son el periodo de CV; 2024–2025 permanece como holdout y no se usa para elegir hiperparámetros.

En cada fold se reconstruyen las variables `lag` y `rolling` únicamente desde el tramo de entrenamiento. Las medias móviles se desplazan para que no incluyan el ingreso del mismo mes que se intenta predecir. Para los doce meses de validación se pronostica recursivamente: el pronóstico anterior puede alimentar las features del siguiente mes, pero el ingreso real observado durante la validación nunca se devuelve al modelo. Esto representa mejor una previsión emitida de una vez para un horizonte de un año y evita que la evaluación reciba información futura.

Las métricas de cada fold se agregan como **media ± desviación estándar muestral**; `ddof=1` estima la variación entre folds con la corrección muestral. Las medias resumen el nivel de error observado y la desviación indica cuánto varió entre periodos; con solo cinco folds, no debe leerse como una garantía estadística de rendimiento futuro.

## Resultados e interpretación

| Métrica CV      | Media ± desviación estándar |
| --------------- | --------------------------: |
| MAE train       |    15.551,11 ± 3.486,28 EUR |
| RMSE train      |    19.713,45 ± 4.711,42 EUR |
| MAE validación  |   64.168,05 ± 11.608,42 EUR |
| RMSE validación |   76.763,51 ± 11.764,57 EUR |

MAE expresa el error absoluto típico en euros y es fácil de comunicar como diferencia mensual. RMSE lo complementa al penalizar con más fuerza los errores grandes, relevantes para planificar capacidad de almacén y transporte o presupuestos. Ambos tratan por igual los errores por encima y por debajo del real: el briefing de TrackFlow no establece cuál de esos errores cuesta más, así que no se puede justificar una pérdida asimétrica sin consultar a Operaciones, Transportistas y Finanzas.

La curva muestra que el RMSE de validación mejora hasta el fold 3 y repunta en los folds 4 y 5. Esto no demuestra por sí solo que añadir datos empeore el modelo: cada fold valida un año distinto, por lo que el tamaño del entrenamiento está confundido con el régimen temporal y posibles cambios de demanda.

Hay además una diferencia importante entre los errores de entrenamiento y de validación. El train se mide con predicciones ajustadas _one-step_ dentro de la muestra, usando el ancla observada del mismo mes del año anterior; la validación mide pronósticos recursivos de doce meses. Por tanto, la brecha es una alerta de generalización, pero mezcla posibles efectos de varianza/sobreajuste, acumulación del error recursivo y deriva temporal; no identifica por sí sola una causa.

El reporte conserva como referencia de escala el MSE YoY del holdout 2024–2025: **9.577.597.079,77 EUR²**. La comparación con los folds previos es contextual, no una comparación equivalente entre periodos.

## Decisión siguiente y pendientes

Como experimento acotado, comparar `min_samples_leaf` **4 y 6** frente al valor actual **2**, usando folds de origen móvil anteriores y una métrica _one-step_ coherente para evaluar regularización; conservar el score recursivo de doce meses como medida operativa. Toda selección se haría dentro de CV histórica y **sin tocar el holdout 2024–2025**.

Quedó pendiente ejecutar esa comparación real de hiperparámetros; la nota propone el experimento, no afirma que sus valores hayan sido evaluados. También queda pendiente acordar con las áreas de negocio el coste relativo de sobreestimar y subestimar, para decidir si hace falta una pérdida asimétrica. Por último, el ruido local ajeno al ticket (cambios de configuración/memoria, briefs, dataset de telemetría, lockfile, script de demo y cachés `__pycache__`) se dejó intacto y fuera del commit: requiere una revisión independiente antes de cualquier limpieza.
