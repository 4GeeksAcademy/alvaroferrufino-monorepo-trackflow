"""Temporal-split and causal-feature checks for TrackFlow sales forecasting."""
import numpy as np
import pandas as pd
import pytest

from scripts.train_sales_forecast import (
    build_features,
    calculate_gini,
    calculate_psi,
    forecast_recursively,
    load_sales_data,
    temporal_split,
    train_and_evaluate,
)


def test_temporal_split_uses_first_eight_and_last_two_years():
    data = load_sales_data()
    train, test = temporal_split(data)

    assert len(train) == 96
    assert len(test) == 24
    assert train["month"].min() == pd.Timestamp("2016-01-01")
    assert train["month"].max() == pd.Timestamp("2023-12-01")
    assert test["month"].min() == pd.Timestamp("2024-01-01")
    assert test["month"].max() == pd.Timestamp("2025-12-01")


def test_split_is_chronological_and_has_no_temporal_overlap():
    train, test = temporal_split(load_sales_data())

    assert train["month"].is_monotonic_increasing
    assert test["month"].is_monotonic_increasing
    assert train["month"].max() < test["month"].min()
    assert set(train["month"]).isdisjoint(set(test["month"]))


def test_features_for_each_month_use_only_prior_revenue():
    data = load_sales_data()
    original_features = build_features(data)
    changed_future = data.copy()
    first_changed_position = 96
    changed_future.loc[first_changed_position:, "revenue_eur"] *= 10
    changed_features = build_features(changed_future)

    # Changing the test period cannot alter features available before test starts.
    pd.testing.assert_frame_equal(
        original_features.iloc[:first_changed_position],
        changed_features.iloc[:first_changed_position],
    )
    # A row's lag-1 and 12-month rolling value exclude its own target.
    position = 96
    assert original_features.loc[position,
                                 "lag_1"] == data.loc[position - 1, "revenue_eur"]
    assert original_features.loc[position, "rolling_mean_3"] == pytest.approx(
        data.loc[position - 3: position - 1, "revenue_eur"].mean()
    )
    assert original_features.loc[position,
                                 "lag_1"] != data.loc[position, "revenue_eur"]


def test_consolidated_revenue_is_positive_and_split_has_no_leakage():
    data = load_sales_data()
    train, test = temporal_split(data)

    assert np.isfinite(data["revenue_eur"]).all()
    assert (data["revenue_eur"] > 0).all()
    assert (train["revenue_eur"] > 0).all()
    assert (test["revenue_eur"] > 0).all()
    assert train["month"].max() < test["month"].min()


def test_load_rejects_a_missing_month(tmp_path):
    data = pd.read_csv("data/raw/trackflow_sales.csv").drop(index=40)
    path = tmp_path / "incomplete_sales.csv"
    data.to_csv(path, index=False)

    with pytest.raises(ValueError, match="every month"):
        load_sales_data(path)


def test_load_rejects_schema_mismatch_and_blank_values(tmp_path):
    data = pd.read_csv("data/raw/trackflow_sales.csv", dtype=str)
    wrong_schema_path = tmp_path / "wrong_schema.csv"
    data.rename(columns={"shipments_processed": "shipment_count"}).to_csv(
        wrong_schema_path, index=False
    )
    with pytest.raises(ValueError, match="columns must exactly match"):
        load_sales_data(wrong_schema_path)

    blank_value_path = tmp_path / "blank_value.csv"
    data.loc[0, "avg_revenue_per_shipment_eur"] = " "
    data.to_csv(blank_value_path, index=False)
    with pytest.raises(ValueError, match="null or empty"):
        load_sales_data(blank_value_path)


def test_gini_is_perfect_for_perfect_and_reversed_rankings():
    actual = np.array([1.0, 2.0, 3.0, 4.0])

    assert calculate_gini(actual, actual) == pytest.approx(1.0)
    assert calculate_gini(actual, actual[::-1]) == pytest.approx(-1.0)


def test_psi_handles_constant_actual_and_rejects_empty_series():
    assert np.isfinite(calculate_psi(np.ones(5), np.ones(5)))
    with pytest.raises(ValueError, match="non-empty"):
        calculate_psi(np.array([]), np.array([]))


def test_yoy_recursive_forecast_does_not_read_test_revenue():
    data = load_sales_data()
    train, test = temporal_split(data)
    _, _, model = train_and_evaluate(data, target_mode="yoy")
    training_history = train[["month", "revenue_eur"]]

    original = forecast_recursively(model, training_history, test, "yoy")
    changed_test = test.copy()
    changed_test["revenue_eur"] = changed_test["revenue_eur"] * 1000
    changed = forecast_recursively(
        model, training_history, changed_test, "yoy")

    for original_values, changed_values in zip(original, changed):
        np.testing.assert_array_equal(original_values, changed_values)
