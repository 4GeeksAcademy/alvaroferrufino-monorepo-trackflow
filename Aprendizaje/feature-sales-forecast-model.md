# Hito 25 — Predicción de ventas con regresión para TrackFlow

**Rama:** `feature/sales-forecast-model`
**Área:** `scripts/`, `tests/pipelines/`, documentación de aprendizaje
**Fuente:** `data/raw/trackflow_sales.csv` (dataset oficial consolidado; se mantiene sin modificaciones).

## Objetivo

Evaluar si la serie mensual de facturación consolidada de TrackFlow permite producir una previsión de apoyo para Dirección y Finanzas. El experimento reserva los últimos dos años completos como prueba, evitando mezclar meses futuros en el entrenamiento.

## Implementación

- `scripts/train_sales_forecast.py` valida que las columnas y el orden coincidan exactamente con el esquema oficial (`month`, `revenue_eur`, `shipments_processed`, `avg_revenue_per_shipment_eur`, `market`), rechaza nulos, cadenas vacías, fechas/números inválidos y valores no finitos; luego filtra `market == "consolidated"` y valida las 120 fechas mensuales de enero de 2016 a diciembre de 2025 y revenue positivo.
- Rutas generadas y verificadas: script `scripts/train_sales_forecast.py`; gráfico `artifacts/sales_forecast_test.png`; guía técnica en inglés `scripts/README.sales-forecast.md`; pruebas `tests/pipelines/test_sales_forecast_split.py`. El entrenamiento fija `random_state=42`.
- El split temporal es de 96 meses de entrenamiento (2016–2023) y 24 meses de test (2024–2025), sin solapamiento.
- Las variables combinan calendario, ciclos del mes, indicadores de febrero y noviembre-diciembre, lags y medias móviles desplazadas. Para el horizonte de test, las predicciones se generan recursivamente y las predicciones previas del ensemble —no los valores reales retenidos— alimentan los siguientes lags y anclas anuales.
- Se eligió `RandomForestRegressor` con semilla `42` en vez de XGBoost para favorecer una explicación accesible del conjunto de árboles en Finanzas y mostrar la dispersión entre árboles. La banda P10–P90 del gráfico se etiqueta como dispersión entre árboles: no es un intervalo de confianza calibrado.
- No se escala: los árboles separan por umbrales y no necesitan variables en una escala común; el target YoY también es una tasa. No se ajusta ningún escalador ni transformación con datos de test.
- Con 96 meses train (84 targets YoY completos), Random Forest permite un ajuste rápido y acotado, y su conjunto de árboles es explicable a Finanzas. El target YoY se eligió porque RF en niveles no extrapola: cuatro meses test superan el máximo train de `1,494,874.34 EUR`.
- La primera formulación predijo niveles EUR absolutos. Se confirmó que cuatro meses test (2024-11, 2024-12, 2025-11, 2025-12) superan el máximo histórico train de `1,494,874.34 EUR`; un Random Forest está limitado por el rango de targets vistos y no puede extrapolar naturalmente esos niveles, lo que generó PSI elevado. Para atender esto se conserva el bosque, pero se entrena con el crecimiento interanual `revenue_t / revenue_(t-12) - 1`. La reconstrucción `revenue_t = revenue_(t-12) * (1 + forecast_yoy)` usa revenue train como ancla en 2024 y solo predicciones anteriores como ancla en 2025. No se usa ningún revenue real de test al pronosticar, y el forecast se evalúa/grafica en EUR.
- La imagen de test se genera en `artifacts/sales_forecast_test.png`; el script informa las métricas de forma reproducible.

## Métricas y lectura

- **MSE (EUR²):** `media((real − predicho)²)`, reportado en EUR². El porcentaje del script `100 × MSE / media(revenue_eur de test)²` es una escala relativa cuadrática adimensional; no es MAPE ni porcentaje de error sobre ingresos.
- **RMSE relativo:** `100 × RMSE / media(revenue_eur de test)`, una escala más legible del error típico frente al ingreso mensual medio (no es MAPE).
- **PSI:** `Σ (proporción_real − proporción_predicha) × ln(proporción_real / proporción_predicha)` en bins definidos por cuantiles de los valores reales. No mide mezcla geográfica US/España: el modelo consume la serie consolidada.
- **Gini:** `Gini = (1 − 2 × AUC_predicho) / (1 − 2 × AUC_perfecto)`, donde cada AUC es el área trapezoidal bajo la curva de Lorenz (proporción acumulada del ingreso real frente a proporción acumulada de meses), ordenada por predicción o por realidad en el ideal. Un ranking perfecto da 1 y uno aleatorio tiende a 0. Evalúa orden relativo, no magnitud de error; no es Gini/AUC de clasificación binaria.
- **K2 Score:** `1 − MSE / media(real_test)²`. El valor 1 es perfecto, 0 indica que el MSE equivale a la escala de media² y un valor negativo supera esa escala. No es el R² convencional, cuya referencia usa la varianza de los valores alrededor de la media.

MSE por sí solo está en escala EUR², es sensible a errores grandes y no indica si se conserva el orden de meses ni si la distribución de predicciones se desplaza. Por ello se reporta también MSE normalizado, RMSE como porcentaje del ingreso medio, Gini, PSI y K2; son diagnósticos complementarios, no garantías.

## Validación y límites

Las pruebas de `tests/pipelines/test_sales_forecast_split.py` comprueban el split, cronología, ausencia de solapamiento, causalidad de las features, positividad, rechazo de meses faltantes y casos sintéticos de PSI/Gini. También cambian los ingresos reales del test por un factor de 1,000 y comprueban que forecast y banda recursiva no cambian. La suite completa terminó con **140 passed, 12 warnings**; los 12 son `DeprecationWarning` de adaptadores date/datetime de SQLite en SQLAlchemy, disparados por pruebas preexistentes de reporting y nightly export; no son warnings del forecast. El test cubre un único bloque contiguo de 24 meses; solo hay 96 observaciones de entrenamiento, y el rango de árboles representa dispersión del modelo, no incertidumbre total. Los resultados no sustituyen la planificación financiera ni constituyen una previsión contable certificada.

**Comparación reproducible en test (2024–2025):**

| Métrica                                    | Antes: niveles EUR | Después: target YoY |
| ------------------------------------------ | -----------------: | ------------------: |
| MSE (EUR²)                                 |  18,981,803,863.82 |    9,577,597,079.77 |
| MSE normalizado `100 × MSE / media(test)²` |            1.1248% |             0.5675% |
| RMSE relativo a la media test              |           10.6056% |             7.5335% |
| PSI                                        |             8.1568 |              2.6031 |
| Gini                                       |             0.8609 |              0.9190 |
| K2                                         |             0.9888 |              0.9943 |

El promedio real del test es `1,299,073.05 EUR`. En esta ventana el detrending mejora todas las métricas reportadas, aunque PSI `2.6031` aún indica diferencia de distribución y el test de dos años no prueba generalización futura. El resultado confirma por qué fue necesario el detrending: RF en niveles tiene salida acotada, mientras que el crecimiento YoY permite reconstruir niveles por encima del máximo de entrenamiento. Se generó `artifacts/sales_forecast_test.png` con forecast en EUR; P10–P90 es dispersión entre árboles transformada a EUR, no intervalo de confianza calibrado.

## Cierre de auditoría y PR

El punto 15 de la auditoría queda cerrado como discrepancia documentada del dataset oficial: el briefing orienta a crecimientos anuales de 3–9%, mientras que la suma anual del CSV da `9.58%` (2017), `1.82%` (2018), `9.42%` (2019), `2.92%` (2020), `8.03%` (2021), `2.80%` (2022), `10.12%` (2023), `3.99%` (2024) y `7.93%` (2025). El CSV oficial `data/raw/trackflow_sales.csv` se conserva sin alterar; se documenta la discrepancia en lugar de ajustar la fuente.

El PR #4 de `feature/sales-forecast-model` fue integrado en `main`. Los cambios de implementación y pruebas corresponden a `d74785a`; la incorporación separada del dataset oficial, a `223c8d3`.

## Aprendizaje

En series temporales, dividir aleatoriamente las filas permitiría que meses posteriores informaran indirectamente sobre periodos anteriores. La separación por fecha y la predicción recursiva hacen explícita la información que estaría disponible al emitir cada pronóstico. También conviene presentar varias métricas: un único error agregado no explica todos los riesgos de decisión.
