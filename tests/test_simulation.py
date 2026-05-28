from datetime import datetime

import pytest

from core.simulation_engine import SimulationEngine
from core.event_log import SimulationHistory
from core.simulation_settings import SimulationConfig
from events.base_event import Event
from model.group import Group
from model.enums import EventCode
from model.processing_point import ProcessingPoint
from model.sensor import Sensor


DETECTION = EventCode.DETECTION.value
WAITING_IN_QUEUE = EventCode.WAITING_IN_QUEUE.value
START_PROCESSING = EventCode.START_PROCESSING.value
END_PROCESSING = EventCode.END_PROCESSING.value
EXPIRED_DATA_DROPPED = EventCode.EXPIRED_DATA_DROPPED.value


class MockWriter:
    def __init__(self):
        self.events = []

    def write(self, events):
        self.events.extend(events)


@pytest.fixture(autouse=True)
def reset_event_counter():
    Event.event_count = 0
    yield
    Event.event_count = 0


def run_simulation(config: SimulationConfig):
    writer = MockWriter()
    engine = SimulationEngine(config, SimulationHistory(writer=writer, batch_size=100_000))
    engine.run_simulation()
    return list(writer.events)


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


def event_key_with_sensor(event):
    (
        _group_id,
        _object_id,
        sensor_id,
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
        sensor_id,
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


def test_queued_task_keeps_fifo_priority_when_arrival_matches_completion():
    start = datetime(2026, 1, 1, 0, 0, 0)
    config = SimulationConfig(
        start=start,
        end=datetime(2026, 1, 1, 0, 12, 0),
        sensors={
            1: Sensor(
                sensor_id=1,
                start_detection=start,
                distribution_id=1,
                expected_value=100.0,
                variance=0.0,
            ),
            5: Sensor(
                sensor_id=5,
                start_detection=datetime(2026, 1, 1, 0, 1, 0),
                distribution_id=1,
                expected_value=100.0,
                variance=0.0,
            ),
        },
        points={
            2: ProcessingPoint(
                processing_point_id=2,
                distribution_id=1,
                expected_value=5.0,
                variance=0.0,
                channels=1,
            ),
            3: ProcessingPoint(
                processing_point_id=3,
                distribution_id=1,
                expected_value=5.0,
                variance=0.0,
                channels=1,
            ),
        },
        paths={1: [2, 3], 5: [3], 2: [3], 3: []},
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

    events = [
        event_key_with_sensor(event)
        for event in run_simulation(config)
        if event[5] == 3 and event[6] in {WAITING_IN_QUEUE, START_PROCESSING, END_PROCESSING}
    ]

    assert events == [
        ("00:00", START_PROCESSING, 3, None, 1, 1),
        ("00:01", WAITING_IN_QUEUE, 3, None, 5, 1),
        ("00:05", END_PROCESSING, 3, None, 1, 1),
        ("00:05", WAITING_IN_QUEUE, 3, 2, 1, 1),
        ("00:05", START_PROCESSING, 3, None, 5, 1),
        ("00:10", END_PROCESSING, 3, None, 5, 1),
        ("00:10", START_PROCESSING, 3, 2, 1, 1),
    ]


def test_expired_data_is_dropped_and_logged_when_processing_disabled():
    start = datetime(2026, 1, 1, 0, 0, 0)
    config = SimulationConfig(
        start=start,
        end=datetime(2026, 1, 1, 0, 10, 0),
        sensors={
            1: Sensor(
                sensor_id=1,
                start_detection=start,
                distribution_id=1,
                expected_value=100.0,
                variance=0.0,
            )
        },
        points={
            2: ProcessingPoint(
                processing_point_id=2,
                distribution_id=1,
                expected_value=2.0,
                variance=0.0,
                channels=1,
            ),
            3: ProcessingPoint(
                processing_point_id=3,
                distribution_id=1,
                expected_value=5.0,
                variance=0.0,
                channels=1,
            ),
        },
        paths={1: [2], 2: [3], 3: []},
        groups={
            1: Group(
                group_id=1,
                start_object_id=1,
                end_object_id=1,
                distribution_id=1,
                expected_lifetime=1.0,
                variance_lifetime=0.0,
            )
        },
        process_expired_data=False,
    )

    events = [event_key(event) for event in run_simulation(config)]

    assert ("00:02", EXPIRED_DATA_DROPPED, 3, 2, 1) in events
    assert ("00:02", START_PROCESSING, 3, 2, 1) not in events
    assert ("00:07", END_PROCESSING, 3, 2, 1) not in events


def test_two_channel_point_processes_first_two_tasks_in_parallel():
    start = datetime(2026, 1, 1, 0, 0, 0)
    config = SimulationConfig(
        start=start,
        end=datetime(2026, 1, 1, 0, 10, 0),
        sensors={
            1: Sensor(
                sensor_id=1,
                start_detection=start,
                distribution_id=1,
                expected_value=1.0,
                variance=0.0,
            )
        },
        points={
            2: ProcessingPoint(
                processing_point_id=2,
                distribution_id=1,
                expected_value=5.0,
                variance=0.0,
                channels=2,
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

    # First two tasks fill both channels without queuing
    assert ("00:00", START_PROCESSING, 2, None, 1) in events
    assert ("00:01", START_PROCESSING, 2, None, 2) in events
    # Third task arrives when both channels are occupied
    assert ("00:02", WAITING_IN_QUEUE, 2, None, 3) in events
    # Channel 1 frees at t=5; the queued task takes it immediately
    assert ("00:05", END_PROCESSING, 2, None, 1) in events
    assert ("00:05", START_PROCESSING, 2, None, 3) in events
    # Channel 2 frees at t=6
    assert ("00:06", END_PROCESSING, 2, None, 2) in events


def test_queued_task_expired_before_reserved_channel_is_dropped():
    # Task B expires while waiting; when task A finishes and B gets a reserved channel,
    # B must be logged as EXPIRED_DATA_DROPPED and the channel freed — not processed.
    start = datetime(2026, 1, 1, 0, 0, 0)
    config = SimulationConfig(
        start=start,
        end=datetime(2026, 1, 1, 0, 15, 0),
        sensors={
            1: Sensor(
                sensor_id=1,
                start_detection=start,
                distribution_id=1,
                expected_value=100.0,
                variance=0.0,
            ),
            2: Sensor(
                sensor_id=2,
                start_detection=datetime(2026, 1, 1, 0, 1, 0),
                distribution_id=1,
                expected_value=100.0,
                variance=0.0,
            ),
        },
        points={
            3: ProcessingPoint(
                processing_point_id=3,
                distribution_id=1,
                expected_value=10.0,
                variance=0.0,
                channels=1,
            )
        },
        paths={1: [3], 2: [3], 3: []},
        groups={
            1: Group(
                group_id=1,
                start_object_id=1,
                end_object_id=1,
                distribution_id=1,
                expected_lifetime=3.0,
                variance_lifetime=0.0,
            )
        },
        process_expired_data=False,
    )

    events = [event_key(event) for event in run_simulation(config)]

    # Task from sensor 1 (t=0, expires t=3): not yet expired at arrival → accepted
    assert ("00:00", START_PROCESSING, 3, None, 1) in events
    # Task from sensor 2 (t=1, expires t=4): channel busy → queued
    assert ("00:01", WAITING_IN_QUEUE, 3, None, 1) in events
    # Task 1 finishes at t=10; queued task gets reserved channel but expired (t=4 < t=10)
    assert ("00:10", END_PROCESSING, 3, None, 1) in events
    assert ("00:10", EXPIRED_DATA_DROPPED, 3, None, 1) in events
    # The expired task must never enter actual processing
    assert ("00:10", START_PROCESSING, 3, None, 1) not in events


def test_all_channels_freed_after_tasks_complete():
    start = datetime(2026, 1, 1, 0, 0, 0)
    point = ProcessingPoint(
        processing_point_id=2,
        distribution_id=1,
        expected_value=5.0,
        variance=0.0,
        channels=2,
    )
    config = SimulationConfig(
        start=start,
        end=datetime(2026, 1, 1, 0, 10, 0),
        sensors={
            1: Sensor(
                sensor_id=1,
                start_detection=start,
                distribution_id=1,
                expected_value=100.0,
                variance=0.0,
            ),
            5: Sensor(
                sensor_id=5,
                start_detection=datetime(2026, 1, 1, 0, 1, 0),
                distribution_id=1,
                expected_value=100.0,
                variance=0.0,
            ),
        },
        points={2: point},
        paths={1: [2], 5: [2], 2: []},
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

    run_simulation(config)

    assert point.busy_channels == 0


def test_no_events_logged_past_end_time():
    start = datetime(2026, 1, 1, 0, 0, 0)
    end = datetime(2026, 1, 1, 0, 5, 0)
    config = SimulationConfig(
        start=start,
        end=end,
        sensors={
            1: Sensor(
                sensor_id=1,
                start_detection=start,
                distribution_id=1,
                expected_value=1.0,
                variance=0.0,
            )
        },
        points={
            2: ProcessingPoint(
                processing_point_id=2,
                distribution_id=1,
                expected_value=10.0,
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

    events = run_simulation(config)

    for event in events:
        action_time = event[7]
        assert action_time <= end, f"Event at {action_time} logged after end_time {end}"


def test_expired_data_is_processed_when_processing_enabled():
    start = datetime(2026, 1, 1, 0, 0, 0)
    config = SimulationConfig(
        start=start,
        end=datetime(2026, 1, 1, 0, 10, 0),
        sensors={
            1: Sensor(
                sensor_id=1,
                start_detection=start,
                distribution_id=1,
                expected_value=100.0,
                variance=0.0,
            )
        },
        points={
            2: ProcessingPoint(
                processing_point_id=2,
                distribution_id=1,
                expected_value=2.0,
                variance=0.0,
                channels=1,
            ),
            3: ProcessingPoint(
                processing_point_id=3,
                distribution_id=1,
                expected_value=5.0,
                variance=0.0,
                channels=1,
            ),
        },
        paths={1: [2], 2: [3], 3: []},
        groups={
            1: Group(
                group_id=1,
                start_object_id=1,
                end_object_id=1,
                distribution_id=1,
                expected_lifetime=1.0,
                variance_lifetime=0.0,
            )
        },
        process_expired_data=True,
    )

    events = [event_key(event) for event in run_simulation(config)]

    assert ("00:02", START_PROCESSING, 3, 2, 1) in events
    assert ("00:07", END_PROCESSING, 3, 2, 1) in events
    assert ("00:02", EXPIRED_DATA_DROPPED, 3, 2, 1) not in events
