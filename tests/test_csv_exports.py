import csv
from datetime import datetime, timedelta
from types import SimpleNamespace

from analytics.csv_exports import write_event_journal_csv


START = datetime(2026, 5, 6, 16, 10)


class FakeEventSession:
    def __init__(self, rows):
        self.rows = rows

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def execute(self, query, execution_options=None):
        return self.rows


def test_event_journal_csv_contains_joined_database_data(tmp_path):
    event = SimpleNamespace(
        event_id=1,
        event_sequence=2,
        message_id=2,
        group_id=3,
        group_name="Группа",
        start_object_id=1,
        end_object_id=10,
        lifetime_distribution_id=1,
        lifetime_distribution_name="Детерминированное",
        lifetime_info_mean=10.0,
        lifetime_info_variance=0.0,
        object_id=4,
        sensor_id=5,
        sensor_name="Датчик",
        sensor_distribution_id=3,
        sensor_distribution_name="Экспоненциальное",
        sensor_interval_mean=2.5,
        sensor_interval_variance=1.0,
        sensor_selection_distribution_id=4,
        sensor_selection_distribution_name="Нормальное",
        sensor_selection_mean=2.0,
        sensor_selection_variance=0.09,
        trigger_number=6,
        detection_time=START,
        relevance_time=START + timedelta(minutes=10),
        node_id=7,
        node_name="Пункт",
        node_type_name="processing_point",
        next_node_id=100,
        next_node_name="ЦПОД",
        processing_distribution_id=3,
        processing_distribution_name="Экспоненциальное",
        processing_time_mean=1.5,
        processing_time_variance=1.0,
        channels=2,
        action_id=3,
        action_name="START_PROCESSING",
        action_time=START + timedelta(minutes=2),
        previous_action_time=START + timedelta(minutes=1),
    )

    path = write_event_journal_csv(
        output_path=tmp_path / "events.csv",
        session_factory=lambda: FakeEventSession([event]),
    )

    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream, delimiter=";"))

    assert len(rows) == 1
    row = rows[0]
    assert row["event_sequence"] == "2"
    assert row["group_name"] == "Группа"
    assert row["sensor_distribution_name"] == "Экспоненциальное"
    assert row["sensor_selection_distribution_name"] == "Нормальное"
    assert row["sensor_selection_mean"] == "2.0"
    assert row["node_name"] == "Пункт"
    assert row["next_node_name"] == "ЦПОД"
    assert row["action_name"] == "START_PROCESSING"
    assert row["message_age_minutes"] == "2.000000"
    assert row["elapsed_since_previous_event_minutes"] == "1.000000"
    assert row["remaining_relevance_minutes"] == "8.000000"
    assert row["is_relevant_at_event"] == "1"


def test_first_event_has_empty_previous_event_duration(tmp_path):
    event = SimpleNamespace(
        event_id=1,
        event_sequence=1,
        message_id=1,
        group_id=1,
        group_name="Группа",
        start_object_id=1,
        end_object_id=1,
        lifetime_distribution_id=1,
        lifetime_distribution_name="Детерминированное",
        lifetime_info_mean=10.0,
        lifetime_info_variance=0.0,
        object_id=1,
        sensor_id=1,
        sensor_name="Датчик",
        sensor_distribution_id=1,
        sensor_distribution_name="Детерминированное",
        sensor_interval_mean=1.0,
        sensor_interval_variance=0.0,
        trigger_number=1,
        detection_time=START,
        relevance_time=START + timedelta(minutes=10),
        node_id=1,
        node_name="Датчик",
        node_type_name="sensor",
        next_node_id=2,
        next_node_name="Пункт",
        processing_distribution_id=None,
        processing_distribution_name=None,
        processing_time_mean=None,
        processing_time_variance=None,
        channels=None,
        action_id=1,
        action_name="DETECTION",
        action_time=START,
        previous_action_time=None,
    )

    path = write_event_journal_csv(
        output_path=tmp_path / "events.csv",
        session_factory=lambda: FakeEventSession([event]),
    )

    with path.open(encoding="utf-8-sig", newline="") as stream:
        row = next(csv.DictReader(stream, delimiter=";"))

    assert row["elapsed_since_previous_event_minutes"] == ""
    assert row["message_age_minutes"] == "0.000000"
