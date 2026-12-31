# TrackFlow sales forecast evaluation report

## Evaluation design

The existing `data/raw/trackflow_sales.csv` is reused without modification. Rows are filtered to `market == "consolidated"` and ordered by `month`; the 96 months from 2016-01 through 2023-12 are evaluated with five expanding `TimeSeriesSplit` folds, each validating the next 12 months. The 2024-2025 holdout remains untouched by CV and is used only for the already-established base YoY MSE comparison.

Each fold rebuilds lag and rolling features from that fold's training slice only. Validation is forecast recursively: only prior training revenue and earlier predictions are available; actual validation `revenue_eur` is never fed back. Calendar fields derive from `month`. The YoY target is reconstructed to EUR using the same-month prior-year anchor. The first 12 months of each training fold are excluded because their YoY targets have no same-month prior-year anchor.

## Fold results

All error metrics are in EUR. Values are reported as mean ± sample standard deviation over folds; training scores are fitted one-step predictions, while validation scores are recursive forward forecasts.

| Fold | Train months | Validation months | Train MAE | Train RMSE | Validation MAE | Validation RMSE |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 36 (2016-01-01–2018-12-01) | 2019-01-01–2019-12-01 | 9,684.11 | 12,007.24 | 68,729.14 | 79,516.12 |
| 2 | 48 (2016-01-01–2019-12-01) | 2020-01-01–2020-12-01 | 14,987.12 | 18,411.12 | 55,399.06 | 70,730.60 |
| 3 | 60 (2016-01-01–2020-12-01) | 2021-01-01–2021-12-01 | 17,462.97 | 22,099.78 | 54,264.80 | 66,140.53 |
| 4 | 72 (2016-01-01–2021-12-01) | 2022-01-01–2022-12-01 | 17,738.93 | 22,816.13 | 60,185.39 | 71,464.67 |
| 5 | 84 (2016-01-01–2022-12-01) | 2023-01-01–2023-12-01 | 17,882.44 | 23,232.96 | 82,261.88 | 95,965.65 |

| Metric | Mean ± standard deviation |
| --- | ---: |
| Training MAE (EUR) | 15,551.11 ± 3,486.28 |
| Training RMSE (EUR) | 19,713.45 ± 4,711.42 |
| Validation MAE (EUR) | 64,168.05 ± 11,608.42 |
| Validation RMSE (EUR) | 76,763.51 ± 11,764.57 |

The base 2024-2025 YoY holdout MSE is **9,577,597,079.77 EUR²**. As a scale comparison (not a like-for-like fold, since CV covers earlier years), squared validation RMSE equals each fold's MSE; fold MSE / base YoY holdout MSE is **0.627 ± 0.201**. Mean validation RMSE is **76,763.51 EUR**.

## Business metric choice

Use MAE as the primary plain-language measure of the typical monthly revenue miss: it remains in EUR and is not dominated as strongly by large November-December errors as RMSE. Retain RMSE as a complementary peak-sensitive measure, because under-forecasting can leave warehouse and carrier capacity short, while over-forecasting can tie up cash and distort budgets. The TrackFlow briefing does not specify whether overestimation or underestimation is more costly; MAE and RMSE are symmetric and cannot encode that business asymmetry. A directional cost weight must be agreed with Warehouse, Carriers, and Finance before choosing an asymmetric loss.

## Ticket answers

1. **Fit classification:** The train/validation gap is a warning about generalization, not proof that model complexity alone causes overfitting. Training errors are one-step in-sample fitted errors, while validation errors are recursive 12-month forecasts; the difference can combine model variance/overfitting, recursive error accumulation, and temporal drift.
2. **Stability by training portion:** Relatively stable across the tested training portions: validation RMSE coefficient of variation is 15.3%, and the mean of the last two folds is within 20% of the first two. The learning curve plots train and forward-validation RMSE against 36, 48, 60, 72, and 84 chronological training months; its points are the same expanding folds listed above. Validation RMSE improves through fold 3, then rises in folds 4 and 5 and reaches its highest value in fold 5. Each training size is paired with a different validation year, so sample size is confounded with temporal regime; the late rise cannot be attributed to training size alone.
3. **Specific corrective action:** As a focused test of the possible variance component, compare Random Forest `min_samples_leaf` values 4 and 6 with the current value 2 using earlier expanding rolling-origin CV and a consistent one-step validation metric; retain the recursive 12-month score as the operational forecast measure. Select only within earlier CV folds and do not tune against the 2024-2025 holdout. This tests regularization without assuming it explains temporal drift or recursive error accumulation.

## TrackFlow fields and scope

The modeled target is `revenue_eur` for `market == "consolidated"`, indexed by `month`. `shipments_processed` and `avg_revenue_per_shipment_eur` are present in the source schema but are not used as predictors: future values are unavailable at forecast time and using held-out values would leak information. The current dataset does not provide separate Los Angeles/Zaragoza series for this model.

Learning curve: [`learning_curve.png`](learning_curve.png).
