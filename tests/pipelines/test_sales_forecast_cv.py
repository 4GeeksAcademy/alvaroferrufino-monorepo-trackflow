"""Chronological validation checks for TrackFlow sales forecast CV."""
import numpy as np
import pandas as pd

from scripts.evaluate_sales_forecast_cv import chronological_splits


def test_time_series_cv_folds_are_ordered_and_do_not_overlap():
    splits = chronological_splits(n_samples=96, n_splits=5, test_size=12)

    assert len(splits) == 5
    previous_validation_end = -1
    previous_train_size = 0
    for train_indices, validation_indices in splits:
        assert len(train_indices) > previous_train_size
        assert np.array_equal(train_indices, np.arange(train_indices[-1] + 1))
        assert train_indices[-1] < validation_indices[0]
        assert validation_indices[0] > previous_validation_end
        assert len(validation_indices) == 12
        assert np.array_equal(
            validation_indices,
            np.arange(validation_indices[0], validation_indices[-1] + 1),
        )
        assert set(train_indices).isdisjoint(validation_indices)
        previous_train_size = len(train_indices)
        previous_validation_end = int(validation_indices[-1])


def test_time_series_cv_ranges_map_to_increasing_months():
    months = pd.date_range("2016-01-01", periods=96, freq="MS")
    splits = chronological_splits()

    for train_indices, validation_indices in splits:
        assert months[train_indices[-1]] < months[validation_indices[0]]
        assert months[validation_indices].is_monotonic_increasing
