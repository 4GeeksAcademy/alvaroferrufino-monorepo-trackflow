# TrackFlow sales forecasting

Run the reproducible monthly consolidated revenue experiment from the repository root (the model uses a fixed `random_state=42`):

```bash
uv run python scripts/train_sales_forecast.py
```

The script reads the immutable source `data/raw/trackflow_sales.csv`, checks its complete 2016–2025 monthly range, reserves 2016–2023 (96 months) for training and 2024–2025 (24 months) for test, forecasts the test recursively, and writes `artifacts/sales_forecast_test.png`. Pass `--data` or `--plot` to change input/output paths without modifying the source data.

The input schema is checked exactly, including column names and order: `month`, `revenue_eur`, `shipments_processed`, `avg_revenue_per_shipment_eur`, `market`. Nulls, blank strings, invalid dates/numbers, and non-finite numeric values are rejected before the consolidated series is modeled. The source has 120 consolidated months from 2016-01-01 through 2025-12-01.

Exact project paths:

- Training script: `scripts/train_sales_forecast.py`
- Generated test chart: `artifacts/sales_forecast_test.png`
- This technical guide: `scripts/README.sales-forecast.md`
- Split/causality/metric tests: `tests/pipelines/test_sales_forecast_split.py`

## Model and feature policy

A `RandomForestRegressor` with `random_state=42` is used instead of XGBoost. With just 96 training months and 84 usable YoY training targets, a modest, bounded-fit model is practical to train; the ensemble is easy to explain to Finance and exposes tree-to-tree dispersion without a separate boosting/tuning stack. P10–P90 across trees is descriptive dispersion, **not a statistically calibrated confidence interval**. Features are calendar indicators/cycles and past revenue lags/rolling means; rolling values are shifted by one month. Test predictions are recursive: only prior training values and earlier ensemble forecasts are used. No scaler is fitted or needed: tree split rules are insensitive to monotonic rescaling of individual feature axes, the target is a YoY rate, and no preprocessing is fitted on test.

The script compares two target formulations with the same split, estimator settings and recursive ensemble-mean feedback:

- **Levels baseline:** directly predicts monthly EUR revenue. Trees are bounded by target values seen at fit time, so they do not extrapolate a continued growth trend. Four test months (2024-11, 2024-12, 2025-11 and 2025-12) exceed the training maximum of EUR 1,494,874.34.
- **YoY detrended model:** predicts the causal annual rate `revenue_t / revenue_(t-12) - 1` using training months only. At forecast time it reconstructs `revenue_t = revenue_(t-12) × (1 + predicted_rate)`. For 2024 the anchor comes from train; for 2025 it comes from the corresponding 2024 forecast. Actual test revenues are never fed back. This keeps Random Forest while moving its target from an absolute level it cannot extrapolate to a seasonal growth rate it can learn.

Observed PSI fell from **8.1568** (levels) to **2.6031** (YoY), though the latter still signals distribution discrepancy and is not a claim of perfect calibration. PSI compares revenue distributions only. The consolidated source has no US/Spain series in this model input, so **it is not a geographic mix PSI**.

## Test metrics

The script reports the following measures for the held-out 24 months:

- **MSE (EUR²):** `mean((actual − predicted)^2)`, reported in EUR². Its dimensionless percentage is `100 × MSE / mean(actual_test)^2`; because it normalizes a squared error by a squared revenue scale, this is **not** a percentage error in revenue and is not MAPE. For an intuitive error-to-revenue percentage, the script also reports `100 × RMSE / mean(actual_test)` (`rmse_pct_of_test_mean`).
- **PSI:** `Σ (actual_share − forecast_share) × ln(actual_share / forecast_share)` across bins formed from actual test quantiles; it measures distribution shift between actual and forecast levels, not the US/Spain mix (the source contains consolidated rows only).
- **Gini:** `Gini = (1 − 2 × AUC_predicted_order) / (1 − 2 × AUC_perfect_order)`, where each AUC is the trapezoidal Lorenz area: cumulative actual-revenue share versus cumulative month share, after ordering months by predicted revenue or (for the ideal) actual revenue. A perfect ordering is 1; a random ordering is around 0. This measures ranking, not error size. Since outcomes are positive continuous revenue, this is a regression-ranking definition, not the conventional binary-classification Gini/AUC formula.
- **K2 Score:** `K2 = 1 − MSE / mean(actual_test)^2`; 1 is perfect, 0 means MSE equals the squared mean-revenue scale, and a negative value means it exceeds that scale. It is not conventional out-of-sample R² (whose denominator is squared deviations from the mean).

MSE alone is insufficient: although it gives squared error magnitude, its EUR² scale is not directly intuitive, larger errors dominate it, and it does not describe whether the model preserves ranking, shifts the output distribution, or how error compares with a normalized mean-revenue scale. PSI, Gini, K2, and RMSE as a percentage of mean revenue provide complementary diagnostics; none guarantees future performance.

### Observed test comparison (2024–2025)

| Metric           |   Levels baseline |    YoY detrended | Interpretation                                   |
| ---------------- | ----------------: | ---------------: | ------------------------------------------------ |
| MSE (EUR²)       | 18,981,803,863.82 | 9,577,597,079.77 | Lower is better                                  |
| MSE normalized   |           1.1248% |          0.5675% | `100 × MSE / mean(test)^2`; not MAPE             |
| RMSE / test mean |          10.6056% |          7.5335% | Lower is better                                  |
| PSI              |            8.1568 |           2.6031 | Actual-vs-forecast revenue distribution shift    |
| Gini             |            0.8609 |           0.9190 | Relative ranking; higher is better               |
| K2               |            0.9888 |           0.9943 | Scale-free score defined above; higher is better |

The actual mean test revenue is EUR 1,299,073.05. The detrended model improves all six reported diagnostics on this one held-out window; the result is not evidence of stable performance on future periods.

## Limitations

There are only 96 training observations and 24 held-out observations. The test period is one contiguous two-year window, so metrics are sensitive to those months and are not proof of stable performance. The dataset is consolidated and cannot validate country/warehouse mix PSI. Tree spread does not include all sources of uncertainty or constitute a calibrated interval. This experiment is decision support for TrackFlow, not an accounting forecast or an automated financial commitment.
