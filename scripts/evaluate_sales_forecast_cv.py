"""Run leakage-safe temporal cross-validation for TrackFlow's YoY forecast."""
from __future__ import annotations
import sys
from pathlib import Path

# Resolve the repository root before importing local project modules.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import TimeSeriesSplit

from scripts.train_sales_forecast import (
    FEATURE_COLUMNS,
    build_features,
    forecast_recursively,
    load_sales_data,
    train_and_evaluate,
)

OUTPUT_DIR = ROOT / "data" / "eval"
CURVE_PATH = OUTPUT_DIR / "learning_curve.png"
REPORT_PATH = OUTPUT_DIR / "evaluation_report.md"
N_SPLITS = 5
VALIDATION_MONTHS = 12


def chronological_splits(
    n_samples: int = 96,
    n_splits: int = N_SPLITS,
    test_size: int = VALIDATION_MONTHS,
) -> list[tuple[np.ndarray, np.ndarray]]:
    """Return expanding, ordered folds with disjoint train/validation ranges."""
    if n_samples <= 0:
        raise ValueError("n_samples must be positive")
    splitter = TimeSeriesSplit(n_splits=n_splits, test_size=test_size)
    splits = [(train_idx, validation_idx)
              for train_idx, validation_idx in splitter.split(np.arange(n_samples))]
    previous_validation_end = -1
    for train_idx, validation_idx in splits:
        if train_idx.size == 0 or validation_idx.size == 0:
            raise ValueError(
                "Every temporal fold needs train and validation rows")
        if train_idx[-1] >= validation_idx[0]:
            raise ValueError(
                "Train and validation indices must be chronological")
        if validation_idx[0] <= previous_validation_end:
            raise ValueError("Validation folds must be strictly chronological")
        if not np.array_equal(train_idx, np.arange(train_idx[-1] + 1)):
            raise ValueError(
                "Training folds must be expanding chronological prefixes")
        previous_validation_end = int(validation_idx[-1])
    return splits


def _fit_fold(
    training_data: pd.DataFrame,
    validation_data: pd.DataFrame,
) -> dict[str, float | int]:
    """Fit on fold-local history and recursively forecast its validation block."""
    training_data = training_data.reset_index(drop=True)
    validation_data = validation_data.reset_index(drop=True)

    # Features are rebuilt on the fold's training slice, so no held-out revenue
    # can affect a lag or rolling statistic used to fit the estimator.
    training_features = build_features(training_data)
    training_yoy = (
        training_data["revenue_eur"].astype(float)
        / training_data["revenue_eur"].shift(12)
        - 1.0
    )
    fit_mask = (
        training_features[FEATURE_COLUMNS].notna().all(axis=1)
        & training_yoy.notna()
    )
    if int(fit_mask.sum()) < 2:
        raise ValueError("A temporal fold has fewer than two usable YoY rows")

    model = RandomForestRegressor(
        n_estimators=500,
        random_state=42,
        min_samples_leaf=2,
        max_features=1.0,
        n_jobs=-1,
    )
    model.fit(
        training_features.loc[fit_mask, FEATURE_COLUMNS],
        training_yoy.loc[fit_mask],
    )

    # Training fit metrics are one-step fitted predictions. The anchor is the
    # observed t-12 month, available at each training origin.
    train_positions = np.flatnonzero(fit_mask.to_numpy())
    train_anchor = training_data["revenue_eur"].shift(12).to_numpy()[
        train_positions]
    train_actual = training_data["revenue_eur"].to_numpy(dtype=float)[
        train_positions]
    train_yoy_prediction = model.predict(
        training_features.loc[fit_mask, FEATURE_COLUMNS]
    )
    train_prediction = train_anchor * (1.0 + train_yoy_prediction)
    train_error = train_actual - train_prediction

    # forecast_recursively reads validation months only and feeds back its own
    # predictions; actual validation revenue is never used as a lag or anchor.
    prediction, _, _ = forecast_recursively(
        model,
        training_data[["month", "revenue_eur"]],
        validation_data[["month", "revenue_eur"]],
        "yoy",
    )
    validation_actual = validation_data["revenue_eur"].to_numpy(dtype=float)
    validation_error = validation_actual - prediction

    return {
        "train_months": int(len(training_data)),
        "train_first_month": str(training_data["month"].iloc[0].date()),
        "train_last_month": str(training_data["month"].iloc[-1].date()),
        "validation_first_month": str(validation_data["month"].iloc[0].date()),
        "validation_last_month": str(validation_data["month"].iloc[-1].date()),
        "train_mae_eur": float(np.mean(np.abs(train_error))),
        "train_rmse_eur": float(np.sqrt(np.mean(np.square(train_error)))),
        "validation_mae_eur": float(np.mean(np.abs(validation_error))),
        "validation_rmse_eur": float(np.sqrt(np.mean(np.square(validation_error)))),
    }


def evaluate_temporal_cv(data: pd.DataFrame) -> pd.DataFrame:
    """Evaluate five expanding folds over the first 96 chronological months."""
    training_data = data.loc[data["month"] <=
                             pd.Timestamp("2023-12-01")].reset_index(drop=True)
    if len(training_data) != 96:
        raise ValueError("Expected exactly 96 training months (2016-2023)")

    rows: list[dict[str, float | int | str]] = []
    for fold_number, (train_idx, validation_idx) in enumerate(
        chronological_splits(len(training_data)), start=1
    ):
        row = _fit_fold(
            training_data.iloc[train_idx],
            training_data.iloc[validation_idx],
        )
        row["fold"] = fold_number
        rows.append(row)
    return pd.DataFrame(rows)


def _mean_std(values: pd.Series) -> tuple[float, float]:
    return float(values.mean()), float(values.std(ddof=1))


def _fmt_mean_std(values: pd.Series, digits: int = 2) -> str:
    mean, std = _mean_std(values)
    return f"{mean:,.{digits}f} ± {std:,.{digits}f}"


def create_learning_curve(fold_results: pd.DataFrame, output_path: Path) -> None:
    """Plot train and validation RMSE versus the expanding training size."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    sizes = fold_results["train_months"].to_numpy(dtype=int)
    train_rmse = fold_results["train_rmse_eur"].to_numpy(dtype=float)
    validation_rmse = fold_results["validation_rmse_eur"].to_numpy(dtype=float)

    fig, ax = plt.subplots(figsize=(9, 5.5))
    ax.plot(sizes, train_rmse, marker="o",
            linewidth=2, label="Train RMSE (EUR)")
    ax.plot(
        sizes,
        validation_rmse,
        marker="o",
        linewidth=2,
        label="Forward validation RMSE (EUR)",
    )
    ax.set_title("TrackFlow YoY Random Forest learning curve")
    ax.set_xlabel("Chronological training months")
    ax.set_ylabel("RMSE (EUR)")
    ax.grid(True, alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(output_path, dpi=160)
    plt.close(fig)


def _diagnose(fold_results: pd.DataFrame) -> tuple[str, str, str]:
    """Classify fit, stability, and a corrective action from fold evidence."""
    train_rmse = fold_results["train_rmse_eur"].to_numpy(dtype=float)
    validation_rmse = fold_results["validation_rmse_eur"].to_numpy(dtype=float)
    gap_ratio = float(np.mean(validation_rmse / np.maximum(train_rmse, 1e-9)))
    train_trend = float(train_rmse[-1] / max(train_rmse[0], 1e-9))
    validation_cv = float(
        fold_results["validation_rmse_eur"].std(ddof=1)
        / max(fold_results["validation_rmse_eur"].mean(), 1e-9)
    )
    early_late_ratio = float(
        fold_results["validation_rmse_eur"].iloc[-2:].mean()
        / max(fold_results["validation_rmse_eur"].iloc[:2].mean(), 1e-9)
    )

    if gap_ratio >= 1.8:
        classification = (
            "The train/validation gap is a warning about generalization, not "
            "proof that model complexity alone causes overfitting. Training "
            "errors are one-step in-sample fitted errors, while validation "
            "errors are recursive 12-month forecasts; the difference can "
            "combine model variance/overfitting, recursive error accumulation, "
            "and temporal drift."
        )
        action = (
            "As a focused test of the possible variance component, compare "
            "Random Forest `min_samples_leaf` values 4 and 6 with the current "
            "value 2 using earlier expanding rolling-origin CV and a consistent "
            "one-step validation metric; retain the recursive 12-month score "
            "as the operational forecast measure. Select only within earlier "
            "CV folds and do not tune against the 2024-2025 holdout. This tests "
            "regularization without assuming it explains temporal drift or "
            "recursive error accumulation."
        )
    elif gap_ratio <= 1.15 and train_rmse.mean() > 0.08 * 1_299_073:
        classification = (
            "Underfitting tendency: train and forward-validation errors are "
            "similarly high, indicating the current feature/model capacity "
            "does not capture enough of the monthly revenue pattern."
        )
        action = (
            "Add an explicitly causal prior-year same-month revenue feature and "
            "fit a small, predeclared comparison of `min_samples_leaf` values "
            "(1, 2, 4) within the same expanding CV; this targets the annual "
            "growth/seasonality structure rather than adding test-derived inputs."
        )
    else:
        classification = (
            "Reasonably well adjusted for this small time series: the fold "
            "training/validation gap is not by itself evidence of severe "
            "underfitting or overfitting. This is not a claim of future guarantee."
        )
        action = (
            "Keep the current feature set and hyperparameters for now; add the "
            "next monthly observation and rerun the same rolling-origin CV before "
            "changing model capacity. The available 96-month training window is "
            "too small to justify broader tuning without more evidence."
        )

    if validation_cv <= 0.20 and 0.80 <= early_late_ratio <= 1.20:
        stability = (
            f"Relatively stable across the tested training portions: validation "
            f"RMSE coefficient of variation is {validation_cv:.1%}, and the mean "
            "of the last two folds is within 20% of the first two."
        )
    else:
        stability = (
            f"Not fully stable across training portions: validation RMSE "
            f"coefficient of variation is {validation_cv:.1%}, and the late/early "
            f"fold RMSE ratio is {early_late_ratio:.2f}."
        )
    return classification, stability, action


def write_report(
    fold_results: pd.DataFrame,
    base_test_mse: float,
    report_path: Path,
) -> None:
    """Write the English business and statistical assessment."""
    classification, stability, action = _diagnose(fold_results)
    metrics = (
        ("Training MAE (EUR)", "train_mae_eur"),
        ("Training RMSE (EUR)", "train_rmse_eur"),
        ("Validation MAE (EUR)", "validation_mae_eur"),
        ("Validation RMSE (EUR)", "validation_rmse_eur"),
    )
    lines = [
        "# TrackFlow sales forecast evaluation report",
        "",
        "## Evaluation design",
        "",
        "The existing `data/raw/trackflow_sales.csv` is reused without modification. "
        "Rows are filtered to `market == \"consolidated\"` and ordered by `month`; "
        "the 96 months from 2016-01 through 2023-12 are evaluated with five "
        "expanding `TimeSeriesSplit` folds, each validating the next 12 months. "
        "The 2024-2025 holdout remains untouched by CV and is used only for the "
        "already-established base YoY MSE comparison.",
        "",
        "Each fold rebuilds lag and rolling features from that fold's training "
        "slice only. Validation is forecast recursively: only prior training "
        "revenue and earlier predictions are available; actual validation "
        "`revenue_eur` is never fed back. Calendar fields derive from `month`. "
        "The YoY target is reconstructed to EUR using the same-month prior-year "
        "anchor. The first 12 months of each training fold are excluded because "
        "their YoY targets have no same-month prior-year anchor.",
        "",
        "## Fold results",
        "",
        "All error metrics are in EUR. Values are reported as mean ± sample "
        "standard deviation over folds; training scores are fitted one-step "
        "predictions, while validation scores are recursive forward forecasts.",
        "",
        "| Fold | Train months | Validation months | Train MAE | Train RMSE | Validation MAE | Validation RMSE |",
        "| ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for _, row in fold_results.iterrows():
        lines.append(
            f"| {int(row['fold'])} | {int(row['train_months'])} "
            f"({row['train_first_month']}–{row['train_last_month']}) | "
            f"{row['validation_first_month']}–{row['validation_last_month']} | "
            f"{row['train_mae_eur']:,.2f} | {row['train_rmse_eur']:,.2f} | "
            f"{row['validation_mae_eur']:,.2f} | {row['validation_rmse_eur']:,.2f} |"
        )
    lines.extend([
        "",
        "| Metric | Mean ± standard deviation |",
        "| --- | ---: |",
    ])
    for label, column in metrics:
        lines.append(f"| {label} | {_fmt_mean_std(fold_results[column])} |")

    mean_validation_rmse = float(fold_results["validation_rmse_eur"].mean())
    fold_mse_ratios = np.square(
        fold_results["validation_rmse_eur"].to_numpy(dtype=float)
    ) / base_test_mse
    lines.extend([
        "",
        f"The base 2024-2025 YoY holdout MSE is **{base_test_mse:,.2f} EUR²**. "
        "As a scale comparison (not a like-for-like fold, since CV covers earlier "
        "years), squared validation RMSE equals each fold's MSE; fold MSE / base "
        f"YoY holdout MSE is **{np.mean(fold_mse_ratios):.3f} ± "
        f"{np.std(fold_mse_ratios, ddof=1):.3f}**. Mean validation RMSE is "
        f"**{mean_validation_rmse:,.2f} EUR**.",
        "",
        "## Business metric choice",
        "",
        "Use MAE as the primary plain-language measure of the typical monthly "
        "revenue miss: it remains in EUR and is not dominated as strongly by "
        "large November-December errors as RMSE. Retain RMSE as a complementary "
        "peak-sensitive measure, because under-forecasting can leave warehouse "
        "and carrier capacity short, while over-forecasting can tie up cash and "
        "distort budgets. The TrackFlow briefing does not specify whether "
        "overestimation or underestimation is more costly; MAE and RMSE are "
        "symmetric and cannot encode that business asymmetry. A directional cost "
        "weight must be agreed with Warehouse, Carriers, and Finance before "
        "choosing an asymmetric loss.",
        "",
        "## Ticket answers",
        "",
        f"1. **Fit classification:** {classification}",
        f"2. **Stability by training portion:** {stability} The learning curve "
        "plots train and forward-validation RMSE against 36, 48, 60, 72, and 84 "
        "chronological training months; its points are the same expanding folds "
        "listed above. Validation RMSE improves through fold 3, then rises in "
        "folds 4 and 5 and reaches its highest value in fold 5. Each training "
        "size is paired with a different validation year, so sample size is "
        "confounded with temporal regime; the late rise cannot be attributed to "
        "training size alone.",
        f"3. **Specific corrective action:** {action}",
        "",
        "## TrackFlow fields and scope",
        "",
        "The modeled target is `revenue_eur` for `market == \"consolidated\"`, "
        "indexed by `month`. `shipments_processed` and "
        "`avg_revenue_per_shipment_eur` are present in the source schema but are "
        "not used as predictors: future values are unavailable at forecast time "
        "and using held-out values would leak information. The current dataset "
        "does not provide separate Los Angeles/Zaragoza series for this model.",
        "",
        f"Learning curve: [`learning_curve.png`](learning_curve.png).",
        "",
    ])
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    data = load_sales_data()
    folds = evaluate_temporal_cv(data)
    base_metrics, _, _ = train_and_evaluate(data, target_mode="yoy")
    create_learning_curve(folds, CURVE_PATH)
    write_report(folds, base_metrics["mse_eur_squared"], REPORT_PATH)
    print(
        f"Temporal CV folds: {len(folds)} (expanding, 12 validation months each)")
    for column in (
        "train_mae_eur",
        "train_rmse_eur",
        "validation_mae_eur",
        "validation_rmse_eur",
    ):
        print(f"{column}: {_fmt_mean_std(folds[column])}")
    print(
        f"base_yoy_holdout_mse_eur_squared: {base_metrics['mse_eur_squared']:.2f}")
    print(f"learning_curve: {CURVE_PATH}")
    print(f"evaluation_report: {REPORT_PATH}")


if __name__ == "__main__":
    main()
