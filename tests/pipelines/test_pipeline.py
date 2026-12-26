"""Unit tests for TrackFlow weekly telemetry KPI transformations."""
from datetime import datetime, timezone
from decimal import Decimal

import pytest

from data.pipelines.weekly_warehouse_client_performance import (
    validate_and_transform_events,
)


@pytest.fixture
def telemetry_events():
    """In-memory TrackFlow telemetry events for Los Angeles and Zaragoza."""
    timestamp = datetime(2026, 7, 14, 12, tzinfo=timezone.utc)
    return [
        {"event_id": "in-1", "event_type": "inbound_order_created",
         "timestamp": timestamp,
         "tags": {"warehouse": "zaragoza", "client_id": "client-a",
                  "quantity": 10}},
        {"event_id": "in-2", "event_type": "inbound_order_created",
         "timestamp": timestamp,
         "tags": {"warehouse": "zaragoza", "client_id": "client-a",
                  "quantity": 7}},
        {"event_id": "out-1", "event_type": "outbound_order_created",
         "timestamp": timestamp,
         "tags": {"warehouse": "zaragoza", "client_id": "client-a"}},
        {"event_id": "out-2", "event_type": "outbound_order_created",
         "timestamp": timestamp,
         "tags": {"warehouse": "zaragoza", "client_id": "client-a"}},
        {"event_id": "stock-1", "event_type": "stock_threshold_triggered",
         "timestamp": timestamp,
         "tags": {"warehouse": "zaragoza", "client_id": "client-a"}},
        {"event_id": "disc-1", "event_type": "inventory_discrepancy_detected",
         "timestamp": timestamp,
         "tags": {"warehouse": "zaragoza", "client_id": "client-a"}},
        {"event_id": "in-lax", "event_type": "inbound_order_created",
         "timestamp": timestamp,
         "tags": {"warehouse": "los_angeles", "client_id": "client-b",
                  "quantity": 4}},
    ]


def test_inbound_volume_sums_received_units(telemetry_events):
    rows, rejected, duplicates = validate_and_transform_events(
        telemetry_events)

    zaragoza_client = next(
        row for row in rows
        if row["warehouse"] == "zaragoza" and row["client_id"] == "client-a"
    )
    # Briefing definition: inbound volume is the sum of inbound event quantities.
    assert zaragoza_client["inbound_units_count"] == 17
    assert rejected == 0
    assert duplicates == 0


def test_outbound_throughput_counts_created_orders(telemetry_events):
    rows, _, _ = validate_and_transform_events(telemetry_events)
    zaragoza_client = next(
        row for row in rows
        if row["warehouse"] == "zaragoza" and row["client_id"] == "client-a"
    )

    assert zaragoza_client["outbound_orders_count"] == 2


def test_stockout_frequency_counts_threshold_events(telemetry_events):
    rows, _, _ = validate_and_transform_events(telemetry_events)
    zaragoza_client = next(
        row for row in rows
        if row["warehouse"] == "zaragoza" and row["client_id"] == "client-a"
    )

    assert zaragoza_client["stockout_events_count"] == 1


def test_discrepancy_rate_is_discrepancies_per_outbound_order(telemetry_events):
    rows, _, _ = validate_and_transform_events(telemetry_events)
    zaragoza_client = next(
        row for row in rows
        if row["warehouse"] == "zaragoza" and row["client_id"] == "client-a"
    )

    # Hand calculation: 1 inventory discrepancy / 2 outbound orders = 0.5.
    assert zaragoza_client["discrepancy_events_count"] == 1
    assert zaragoza_client["discrepancy_rate"] == Decimal("0.5")


def test_rejects_malformed_inbound_quantity_without_emitting_kpis(telemetry_events):
    malformed_event = {
        "event_id": "bad-inbound",
        "event_type": "inbound_order_created",
        "timestamp": datetime(2026, 7, 14, 12, tzinfo=timezone.utc),
        "tags": {"warehouse": "zaragoza", "client_id": "client-invalid",
                 "quantity": "ten"},
    }

    rows, rejected, duplicates = validate_and_transform_events(
        [*telemetry_events, malformed_event]
    )

    assert rejected == 1
    assert duplicates == 0
    assert all(row["client_id"] != "client-invalid" for row in rows)


def test_discrepancy_rate_is_zero_when_no_outbound_orders(telemetry_events):
    inbound_only = [
        event for event in telemetry_events
        if event["event_id"] == "in-1"
    ]
    rows, rejected, duplicates = validate_and_transform_events(inbound_only)

    assert rejected == 0
    assert duplicates == 0
    assert rows[0]["discrepancy_rate"] == Decimal(0)
