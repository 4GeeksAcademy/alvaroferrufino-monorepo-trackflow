"""Train and evaluate TrackFlow's monthly consolidated revenue forecast."""
from __future__ import annotations
from pathlib import Path
import argparse
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.ensemble import RandomForestRegressor


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA_PATH = ROOT / "data" / "raw" / "trackflow_sales.csv"
DEFAULT_PLOT_PATH = ROOT / "artifacts" / "sales_forecast_test.png"
START_DATE = pd.Timestamp("2016-01-01")
END_DATE = pd.Timestamp("2025-12-01")
TRAIN_END_DATE = pd.Timestamp("2023-12-01")
EXPECTED_MONTHS = pd.date_range(START_DATE, END_DATE, freq="MS")
EXPECTED_DATA_COLUMNS = [
    "month",
    "revenue_eur",
    "shipments_processed",
    "avg_revenue_per_shipment_eur",
    "market",
]
FEATURE_COLUMNS = [
    "year_index",
    "month_sin",
    "month_cos",
    "is_february",
    "is_peak_season",
    "lag_1",
    "lag_2",
    "lag_3",
    "lag_6",
    "lag_12",
    "rolling_mean_3",
    "rolling_mean_6",
    "rolling_mean_12",
]


def load_sales_data(path: Path = DEFAULT_DATA_PATH) -> pd.DataFrame:
    """Load the consolidated TrackFlow series and enforce its data contract."""
    data = pd.read_csv(path, dtype={"month": "string", "market": "string"})
    if data.columns.tolist() != EXPECTED_DATA_COLUMNS:
        raise ValueError(
            "Sales data columns must exactly match the official schema: "
            f"{EXPECTED_DATA_COLUMNS}"
        )
    if data.isna().any().any():
        raise ValueError("Sales data must not contain null or empty values")
    for column in EXPECTED_DATA_COLUMNS:
        if data[column].astype("string").str.strip().eq("").any():
            raise ValueError(
                "Sales data must not contain null or empty values")

    data["month"] = pd.to_datetime(data["month"], errors="coerce")
    for column in (
        "revenue_eur",
        "shipments_processed",
        "avg_revenue_per_shipment_eur",
    ):
        data[column] = pd.to_numeric(data[column], errors="coerce")
    if data.isna().any().any():
        raise ValueError("Sales data contains invalid dates or numeric values")
    numeric_values = data[[
        "revenue_eur",
        "shipments_processed",
        "avg_revenue_per_shipment_eur",
    ]].to_numpy(dtype=float)
    if not np.isfinite(numeric_values).all():
        raise ValueError("Sales numeric values must be finite")

    if not data["market"].isin(["us", "spain", "consolidated"]).all():
        raise ValueError("Market must be one of: us, spain, consolidated")
    data = data.loc[data["market"] == "consolidated", ["month", "revenue_eur"]]
    data = data.sort_values("month").reset_index(drop=True)
    if data.empty:
        raise ValueError("No consolidated TrackFlow sales rows found")
    if data[["month", "revenue_eur"]].isna().any().any():
        raise ValueError("Consolidated month/revenue values must not be null")
    if data["month"].duplicated().any():
        raise ValueError("Consolidated sales months must be unique")
    if data["month"].iloc[0] != START_DATE or data["month"].iloc[-1] != END_DATE:
        raise ValueError("Sales dates must span 2016-01-01 through 2025-12-01")
    if not data["month"].reset_index(drop=True).equals(pd.Series(EXPECTED_MONTHS, name="month")):
        raise ValueError(
            "Consolidated sales data must contain every month in order")
    if not np.isfinite(data["revenue_eur"].to_numpy(dtype=float)).all():
        raise ValueError("Revenue values must be finite")
    if (data["revenue_eur"] <= 0).any():
        raise ValueError("Revenue values must be positive")
    return data


def build_features(data: pd.DataFrame) -> pd.DataFrame:
    """Create calendar and past-only revenue features for each forecast month.

    Lag/rolling values for month t use revenue only through t-1. For the
    multi-step test forecast, test revenue is never fed back into later rows.
    """
    months = pd.DatetimeIndex(data["month"])
    month_number = months.month
    features = pd.DataFrame(index=data.index)
    features["year_index"] = months.year - START_DATE.year
    features["month_sin"] = np.sin(2 * np.pi * (month_number - 1) / 12)
    features["month_cos"] = np.cos(2 * np.pi * (month_number - 1) / 12)
    features["is_february"] = (month_number == 2).astype(int)
    features["is_peak_season"] = np.isin(month_number, [11, 12]).astype(int)

    historical_revenue = data["revenue_eur"].astype(float)
    for lag in (1, 2, 3, 6, 12):
        features[f"lag_{lag}"] = historical_revenue.shift(lag)
    # shift(1) prevents the current month's target from entering its rolling features.
    prior_revenue = historical_revenue.shift(1)
    for window in (3, 6, 12):
        features[f"rolling_mean_{window}"] = prior_revenue.rolling(
            window=window, min_periods=window
        ).mean()
    return features


def temporal_split(
    data: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split the 120-month series into 96 train and 24 test months."""
    train = data.loc[data["month"] <= TRAIN_END_DATE].copy()
    test = data.loc[data["month"] > TRAIN_END_DATE].copy()
    if len(train) != 96 or len(test) != 24:
        raise ValueError(
            "Expected 96 train months (2016-2023) and 24 test months")
    if train["month"].max() >= test["month"].min():
        raise ValueError("Train and test periods must not overlap")
    return train.reset_index(drop=True), test.reset_index(drop=True)


def calculate_psi(
    actual: np.ndarray, predicted: np.ndarray, bins: int = 10
) -> float:
    """Calculate population stability index between actual and predicted values.

    PSI = sum((actual_share - predicted_share) * ln(actual_share / predicted_share));
    bins are determined from actual test quantiles and zero shares are smoothed.
    """
    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)
    if actual.size == 0 or predicted.size == 0:
        raise ValueError("PSI requires non-empty actual and predicted arrays")
    if bins < 1:
        raise ValueError("bins must be at least 1")
    quantile_edges = np.unique(np.quantile(
        actual, np.linspace(0, 1, bins + 1)))
    if len(quantile_edges) < 2:
        center = float(actual[0])
        edges = np.array([center - 0.5, center + 0.5])
    else:
        edges = quantile_edges
    edges[0] = -np.inf
    edges[-1] = np.inf
    actual_counts = np.histogram(actual, bins=edges)[0].astype(float)
    predicted_counts = np.histogram(predicted, bins=edges)[0].astype(float)
    actual_share = np.clip(actual_counts / actual_counts.sum(), 1e-6, None)
    predicted_share = np.clip(
        predicted_counts / predicted_counts.sum(), 1e-6, None)
    return float(np.sum((actual_share - predicted_share) * np.log(actual_share / predicted_share)))


def calculate_gini(actual: np.ndarray, predicted: np.ndarray) -> float:
    """Return normalized regression Gini:
    ``(1 - 2 * AUC_predicted_order) / (1 - 2 * AUC_perfect_order)``.

    Values are ranked by predicted revenue; the Lorenz curve accumulates
    non-negative actual revenue. A perfect rank has Gini 1; random rank is
    approximately 0. AUC here is the area under cumulative revenue share versus
    cumulative month share. The metric assesses ordering, not EUR error magnitude.
    """
    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)
    order = np.argsort(predicted, kind="stable")
    ranked_actual = np.maximum(actual[order], 0)
    total = ranked_actual.sum()
    if total == 0:
        return 0.0
    cumulative_revenue = np.concatenate(
        ([0.0], np.cumsum(ranked_actual) / total))
    cumulative_population = np.linspace(0.0, 1.0, len(ranked_actual) + 1)
    lorenz_area = float(np.trapezoid(
        cumulative_revenue, cumulative_population))
    # Reverse ranking is negative; normalize against the perfect ordering's Gini.
    perfect_order = np.argsort(actual, kind="stable")
    perfect_revenue = np.maximum(actual[perfect_order], 0)
    perfect_cumulative = np.concatenate(
        ([0.0], np.cumsum(perfect_revenue) / total))
    perfect_area = float(np.trapezoid(
        perfect_cumulative, cumulative_population))
    perfect_gini = 1.0 - 2.0 * perfect_area
    raw_gini = 1.0 - 2.0 * lorenz_area
    return float(raw_gini / perfect_gini) if perfect_gini > 0 else 0.0


def calculate_k2_score(actual: np.ndarray, predicted: np.ndarray) -> float:
    """Calculate ``K2 = 1 - MSE / mean(actual)^2`` on the evaluation period.

    This scale-free score complements MSE: 1 is perfect; 0 means MSE equals
    mean(actual)^2, and negative values exceed that reference scale.
    """
    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)
    mean_actual = float(np.mean(actual))
    if mean_actual == 0:
        return 0.0
    mse = float(np.mean(np.square(actual - predicted)))
    return float(1.0 - mse / (mean_actual**2))


def forecast_recursively(
    model: RandomForestRegressor,
    training_history: pd.DataFrame,
    test: pd.DataFrame,
    target_mode: str,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Forecast months using prior training values and prior ensemble forecasts.

    The ``test`` frame supplies calendar months only; its revenue column is
    deliberately never read. Per-tree predictions are reconstructed into EUR
    before computing the descriptive P10-P90 spread.
    """
    history = training_history[["month", "revenue_eur"]].copy()
    ensemble_predictions: list[float] = []
    lower: list[float] = []
    upper: list[float] = []
    for month in test["month"]:
        forecast_row = pd.concat(
            [history, pd.DataFrame(
                [{"month": month, "revenue_eur": np.nan}])],
            ignore_index=True,
        )
        features = build_features(forecast_row).iloc[[-1]][FEATURE_COLUMNS]
        tree_targets = np.asarray([
            estimator.predict(features.to_numpy())[0]
            for estimator in model.estimators_
        ], dtype=float)
        if target_mode == "yoy":
            prior_year_month = month - pd.DateOffset(years=1)
            prior_year_value = float(
                history.loc[history["month"] == prior_year_month,
                            "revenue_eur"].iloc[0]
            )
            tree_revenues = prior_year_value * (1.0 + tree_targets)
        elif target_mode == "levels":
            tree_revenues = tree_targets
        else:
            raise ValueError("target_mode must be 'levels' or 'yoy'")
        prediction = float(tree_revenues.mean())
        ensemble_predictions.append(prediction)
        lower.append(float(np.quantile(tree_revenues, 0.10)))
        upper.append(float(np.quantile(tree_revenues, 0.90)))
        history = pd.concat(
            [history, pd.DataFrame(
                [{"month": month, "revenue_eur": prediction}])],
            ignore_index=True,
        )
    return (np.asarray(ensemble_predictions), np.asarray(lower),
            np.asarray(upper))


def train_and_evaluate(
    data: pd.DataFrame,
    target_mode: str = "yoy",
) -> tuple[dict[str, float], pd.DataFrame, RandomForestRegressor]:
    """Fit and recursively forecast with either levels or YoY growth targets.

    ``yoy`` predicts ``revenue_t / revenue_(t-12) - 1`` and reconstructs EUR
    revenue from the same calendar month one year earlier. During the test,
    values from the held-out actual series are never fed into the forecast.
    ``levels`` preserves the original direct-revenue baseline for comparison.

    Random Forest is kept for a compact, inspectable ensemble; detrending moves
    the learned target from an unbounded EUR level to a learnable seasonal rate.
    Per-tree recursive paths provide the P10-P90 tree-spread band, not a
    calibrated confidence interval.
    """
    if target_mode not in {"levels", "yoy"}:
        raise ValueError("target_mode must be 'levels' or 'yoy'")
    train, test = temporal_split(data)
    full_features = build_features(data)
    train_features = full_features.loc[train.index]
    # No scaler is required. Fit on rows with complete causal features and
    # (for YoY) a known same-month prior-year target.
    train_target = train["revenue_eur"].astype(float)
    if target_mode == "yoy":
        train_target = train_target / train["revenue_eur"].shift(12) - 1.0
    train_mask = (
        train_features[FEATURE_COLUMNS].notna().all(axis=1)
        & train_target.notna()
    )
    model = RandomForestRegressor(
        n_estimators=500,
        random_state=42,
        min_samples_leaf=2,
        max_features=1.0,
        n_jobs=-1,
    )
    model.fit(train_features.loc[train_mask, FEATURE_COLUMNS],
              train_target.loc[train_mask])

    training_history = data.loc[data["month"] <= TRAIN_END_DATE,
                                ["month", "revenue_eur"]].copy()
    predicted, lower, upper = forecast_recursively(
        model, training_history, test, target_mode
    )

    actual = test["revenue_eur"].to_numpy(dtype=float)
    mse = float(np.mean(np.square(actual - predicted)))
    mean_revenue = float(np.mean(actual))
    metrics = {
        "mse_eur_squared": mse,
        "mse_pct_of_test_mean": float(100.0 * mse / mean_revenue**2),
        "rmse_pct_of_test_mean": float(100.0 * np.sqrt(mse) / mean_revenue),
        "psi": calculate_psi(actual, predicted),
        "gini": calculate_gini(actual, predicted),
        "k2_score": calculate_k2_score(actual, predicted),
        "test_mean_revenue_eur": mean_revenue,
    }
    results = test.copy()
    results["predicted_revenue_eur"] = predicted
    results["prediction_p10_eur"] = lower
    results["prediction_p90_eur"] = upper
    results["target_mode"] = target_mode
    return metrics, results, model


def create_plot(results: pd.DataFrame, output_path: Path) -> None:
    """Save actual-vs-forecast test plot with tree spread as a variability band."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(12, 6))
    dates = results["month"]
    ax.plot(dates, results["revenue_eur"], marker="o",
            linewidth=2, label="Actual revenue")
    ax.plot(dates, results["predicted_revenue_eur"],
            marker="o", linewidth=2, label="Forecast")
    ax.fill_between(
        dates,
        results["prediction_p10_eur"],
        results["prediction_p90_eur"],
        alpha=0.2,
        label="Tree spread P10–P90 (not a calibrated confidence interval)",
    )
    ax.set_title(
        "TrackFlow consolidated monthly revenue forecast — 2024–2025 (YoY target)"
    )
    ax.set_xlabel("Month")
    ax.set_ylabel("Revenue (EUR)")
    ax.text(
        0.01,
        0.02,
        "P10–P90 shows dispersion across trees, not a calibrated confidence interval.",
        transform=ax.transAxes,
        fontsize=8,
        color="dimgray",
    )
    ax.grid(True, alpha=0.3)
    ax.legend()
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(output_path, dpi=160)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA_PATH)
    parser.add_argument("--plot", type=Path, default=DEFAULT_PLOT_PATH)
    args = parser.parse_args()

    data = load_sales_data(args.data)
    baseline_metrics, _, _ = train_and_evaluate(data, target_mode="levels")
    metrics, results, _ = train_and_evaluate(data, target_mode="yoy")
    create_plot(results, args.plot)
    print("Train: 96 months (2016-01 through 2023-12)")
    print("Test:  24 months (2024-01 through 2025-12)")
    metric_names = (
        "mse_eur_squared",
        "mse_pct_of_test_mean",
        "rmse_pct_of_test_mean",
        "psi",
        "gini",
        "k2_score",
    )
    print("Metric comparison (levels baseline vs. YoY target):")
    for name in metric_names:
        print(f"{name}: {baseline_metrics[name]:.10f} -> {metrics[name]:.10f}")
    print(f"test_mean_revenue_eur: {metrics['test_mean_revenue_eur']:.10f}")
    print("mse_pct_of_test_mean = 100 * MSE / mean(test revenue)^2; not MAPE.")
    print("rmse_pct_of_test_mean = 100 * RMSE / mean(test revenue).")
    print(
        "PSI compares actual vs. predicted revenue distributions; "
        "it does not measure US/Spain geographic mix."
    )
    print(
        "P10-P90 is dispersion across Random Forest trees, "
        "not a calibrated confidence interval."
    )
    print(f"plot: {args.plot.resolve()}")


if __name__ == "__main__":
    main()
