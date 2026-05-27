from datetime import datetime
import sys
import types

import pytest

fake_db_module = types.ModuleType("db.add_events")
captured_events = []
fake_db_module.add_events = lambda data: captured_events.extend(data)
sys.modules["db.add_events"] = fake_db_module

from core.simulation import SimulationEngine, SimulationHistory
from core.simulation_settings import SimulationConfig
from events.base_event import Event
from model.group import Group
from model.processing_point import ProcessingPoint
from model.sensor import Sensor


DETECTION = 2
WAITING_IN_QUEUE = 3
START_PROCESSING = 4
END_PROCESSING = 5


@pytest.fixture(autouse=True)
def reset_simulation_state():
    captured_events.clear()
    Event.event_count = 0
    yield
    captured_events.clear()


def run_simulation(config: SimulationConfig):
    engine = SimulationEngine(config, SimulationHistory(batch_size=100_000))
    engine.run_simulation()
    return list(captured_events)


def event_key(event):
    (
        _group_id,
        _object_id,
        _sensor_id,
        trigger_number,
        source_id,
        location_point_id,
        action_id,
        action_time,
        _relevance_time,
    ) = event
    return (
        action_time.strftime("%H:%M"),
        action_id,
        location_point_id,
        source_id,
        trigger_number,
    )


def test_sensor_detects_object_from_groups_and_counts_triggers():
    sensor = Sensor(
        sensor_id=1,
        start_detection=datetime(2026, 1, 1, 0, 0, 0),
        distribution_id=1,
        expected_value=1.0,
        variance=0.0,
    )
    groups = {
        7: Group(
            group_id=7,
            start_object_id=42,
            end_object_id=42,
            distribution_id=1,
            expected_lifetime=10.0,
            variance_lifetime=0.0,
        )
    }

    assert sensor.detect(groups) == (7, 42)
    assert sensor.get_trigger_count() == 1

    assert sensor.detect({}) == (None, None)
    assert sensor.get_trigger_count() == 1


def test_single_channel_deterministic_queue_processes_in_fifo_order():
    start = datetime(2026, 1, 1, 0, 0, 0)
    config = SimulationConfig(
        start=start,
        end=datetime(2026, 1, 1, 0, 20, 0),
        sensors={
            1: Sensor(
                sensor_id=1,
                start_detection=start,
                distribution_id=1,
                expected_value=2.0,
                variance=0.0,
            )
        },
        points={
            2: ProcessingPoint(
                processing_point_id=2,
                distribution_id=1,
                expected_value=5.0,
                variance=0.0,
                channels=1,
            )
        },
        paths={1: [2], 2: []},
        groups={
            1: Group(
                group_id=1,
                start_object_id=1,
                end_object_id=1,
                distribution_id=1,
                expected_lifetime=100.0,
                variance_lifetime=0.0,
            )
        },
    )

    events = [event_key(event) for event in run_simulation(config)]

    assert ("00:00", START_PROCESSING, 2, None, 1) in events
    assert ("00:05", END_PROCESSING, 2, None, 1) in events
    assert ("00:05", START_PROCESSING, 2, None, 2) in events
    assert ("00:10", END_PROCESSING, 2, None, 2) in events
    assert ("00:10", START_PROCESSING, 2, None, 3) in events
    assert ("00:15", END_PROCESSING, 2, None, 3) in events
    assert ("00:15", START_PROCESSING, 2, None, 4) in events
    assert ("00:20", END_PROCESSING, 2, None, 4) in events
    assert ("00:20", START_PROCESSING, 2, None, 5) in events

    assert ("00:02", WAITING_IN_QUEUE, 2, None, 2) in events
    assert ("00:04", WAITING_IN_QUEUE, 2, None, 3) in events
    assert ("00:06", WAITING_IN_QUEUE, 2, None, 4) in events


def test_processing_route_preserves_source_id_between_points():
    start = datetime(2026, 1, 1, 0, 0, 0)
    config = SimulationConfig(
        start=start,
        end=datetime(2026, 1, 1, 0, 8, 0),
        sensors={
            1: Sensor(
                sensor_id=1,
                start_detection=start,
                distribution_id=1,
                expected_value=10.0,
                variance=0.0,
            )
        },
        points={
            2: ProcessingPoint(
                processing_point_id=2,
                distribution_id=1,
                expected_value=3.0,
                variance=0.0,
                channels=1,
            ),
            3: ProcessingPoint(
                processing_point_id=3,
                distribution_id=1,
                expected_value=2.0,
                variance=0.0,
                channels=1,
            ),
            4: ProcessingPoint(
                processing_point_id=4,
                distribution_id=1,
                expected_value=1.0,
                variance=0.0,
                channels=1,
            ),
        },
        paths={1: [2], 2: [3, 4], 3: [], 4: []},
        groups={
            1: Group(
                group_id=1,
                start_object_id=1,
                end_object_id=1,
                distribution_id=1,
                expected_lifetime=100.0,
                variance_lifetime=0.0,
            )
        },
    )

    events = [event_key(event) for event in run_simulation(config)]

    assert ("00:00", DETECTION, 1, None, 1) in events
    assert ("00:00", START_PROCESSING, 2, None, 1) in events
    assert ("00:03", END_PROCESSING, 2, None, 1) in events
    assert ("00:03", START_PROCESSING, 3, 2, 1) in events
    assert ("00:03", START_PROCESSING, 4, 2, 1) in events
    assert ("00:04", END_PROCESSING, 4, 2, 1) in events
    assert ("00:05", END_PROCESSING, 3, 2, 1) in events
