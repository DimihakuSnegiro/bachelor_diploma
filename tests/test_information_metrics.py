from argparse import ArgumentTypeError
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

from analytics import information_metrics


@pytest.mark.parametrize(
    ("value", "expected_seconds"),
    [
        ("250ms", 0.25),
        ("90s", 90),
        ("30m", 1800),
        ("1.5h", 5400),
        ("1h 30m", 5400),
        ("2d4h5m", 187500),
    ],
)
def test_parse_bucket_interval(value, expected_seconds):
    interval = information_metrics.parse_bucket_interval(value)

    assert interval.total_seconds() == pytest.approx(expected_seconds)


@pytest.mark.parametrize("value", ["", "0s", "-1h", "1 hour", "1h+30m"])
def test_parse_bucket_interval_rejects_invalid_values(value):
    with pytest.raises(ArgumentTypeError):
        information_metrics.parse_bucket_interval(value)


def test_bucket_interval_must_be_positive_timedelta():
    with pytest.raises(TypeError):
        information_metrics.bucket_interval_seconds(60)
    with pytest.raises(ValueError):
        information_metrics.bucket_interval_seconds(timedelta(0))
    with pytest.raises(ValueError):
        information_metrics.bucket_interval_seconds(timedelta(seconds=-1))


def test_bucket_sql_is_parameterized_and_keeps_exact_final_boundary():
    query = str(information_metrics.SENSOR_TIME_QUERY)

    assert ":bucket_seconds" in query
    assert ":analysis_start" in query
    assert ":analysis_end" in query
    assert "INTERVAL '1 hour'" not in query
    assert "CEIL(" in query
    assert "buckets.is_last" in query


class _FakeResult:
    def __init__(self, rows):
        self._rows = rows

    def all(self):
        return self._rows


class _FakeSession:
    def __init__(self, rows):
        self.rows = rows
        self.calls = []

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def execute(self, query, parameters):
        self.calls.append((query, parameters))
        return _FakeResult(self.rows)


@pytest.mark.parametrize(
    ("loader_name", "row"),
    [
        (
            "load_sensor_time_metrics",
            SimpleNamespace(
                bucket_index=0,
                bucket_start=datetime(2026, 5, 6, 16, 10),
                sensor_id=1,
                node_name="Датчик 1",
                messages_count=3,
            ),
        ),
        (
            "load_relevance_time_metrics",
            SimpleNamespace(
                bucket_index=0,
                bucket_start=datetime(2026, 5, 6, 16, 10),
                generated_in_bucket=3,
                generated_messages=3,
                relevant_messages=2,
                delivered_outdated_messages=1,
                dropped_messages=0,
                relevant_in_bucket=2,
                delivered_outdated_in_bucket=1,
                dropped_in_bucket=0,
            ),
        ),
        (
            "load_completeness_time_metrics",
            SimpleNamespace(
                bucket_index=0,
                bucket_start=datetime(2026, 5, 6, 16, 10),
                total_objects=10,
                informed_objects=7,
            ),
        ),
    ],
)
def test_loaders_pass_custom_interval_to_query(monkeypatch, loader_name, row):
    session = _FakeSession([row])
    monkeypatch.setattr(information_metrics, "SessionLocal", lambda: session)

    metrics = getattr(information_metrics, loader_name)(timedelta(minutes=15))

    assert len(metrics) == 1
    assert session.calls[0][1] == {
        "bucket_seconds": 900.0,
        "analysis_start": None,
        "analysis_end": None,
    }


def test_loader_passes_requested_simulation_bounds(monkeypatch):
    session = _FakeSession([])
    monkeypatch.setattr(information_metrics, "SessionLocal", lambda: session)
    start = datetime(2026, 5, 6, 10)
    end = datetime(2026, 5, 6, 12)

    information_metrics.load_sensor_time_metrics(
        timedelta(minutes=15),
        start,
        end,
    )

    assert session.calls[0][1] == {
        "bucket_seconds": 900.0,
        "analysis_start": start,
        "analysis_end": end,
    }


def test_analysis_bounds_must_be_ordered():
    start = datetime(2026, 5, 6, 10)

    with pytest.raises(ValueError, match="окончания"):
        information_metrics._bucket_query_parameters(
            timedelta(minutes=15),
            start,
            start,
        )


def test_relevance_metric_separates_late_and_dropped_messages():
    metric = information_metrics.RelevanceTimeMetric(
        bucket_index=0,
        bucket_start=datetime(2026, 5, 6, 16, 10),
        generated_in_bucket=10,
        generated_messages=10,
        relevant_messages=5,
        delivered_outdated_messages=2,
        dropped_messages=1,
        relevant_in_bucket=5,
        delivered_outdated_in_bucket=2,
        dropped_in_bucket=1,
        remaining_messages=2,
    )

    assert metric.delivered_in_bucket == 7
    assert metric.outdated_messages == 3
    assert metric.relevant_percent == pytest.approx(50)
    assert metric.outdated_percent == pytest.approx(30)
    assert metric.remaining_percent == pytest.approx(20)
