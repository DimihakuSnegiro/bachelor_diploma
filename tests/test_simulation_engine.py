from collections import Counter
from datetime import datetime, timedelta
import random

import numpy as np
import pytest

from domain.enums import EventCode
from domain.group import Group
from domain.processing_point import ProcessingPoint
from domain.sensor import Sensor
from simulation import simulation as simulation_module
from simulation.simulation import SimulationEngine, SimulationHistory
from simulation.simulation_settings import SimulationConfig
from utils import generate_time as generate_time_module


START = datetime(2026, 1, 1)


def run_in_memory(monkeypatch, config):
    written_messages = []
    written_events = []

    def capture(messages, events):
        written_messages.extend(messages)
        written_events.extend(events)

    monkeypatch.setattr(simulation_module, "write_dynamics", capture)
    SimulationEngine(config, SimulationHistory(batch_size=10)).run_simulation()
    return written_messages, written_events


def make_config(
    *,
    end_minutes,
    sensor_interval,
    point_specs,
    lifetime=10.0,
    process_expired_data=True,
):
    sensors = {
        1: Sensor(
            sensor_id=1,
            start_detection=START,
            distribution_id=1,
            expected_value=sensor_interval,
            variance=0.0,
            available_group_ids=(1,),
        )
    }
    points = {
        point_id: ProcessingPoint(
            processing_point_id=point_id,
            distribution_id=1,
            expected_value=processing_time,
            variance=0.0,
            channels=channels,
        )
        for point_id, processing_time, channels in point_specs
    }
    point_ids = list(points)
    next_node = {1: point_ids[0]}
    next_node.update(
        {
            point_id: (
                point_ids[index + 1]
                if index + 1 < len(point_ids)
                else None
            )
            for index, point_id in enumerate(point_ids)
        }
    )
    return SimulationConfig(
        start=START,
        end=START + timedelta(minutes=end_minutes),
        sensors=sensors,
        points=points,
        groups={
            1: Group(
                group_id=1,
                start_object_id=1,
                end_object_id=1,
                distribution_id=1,
                expected_lifetime=lifetime,
                variance_lifetime=0.0,
            )
        },
        next_node=next_node,
        process_expired_data=process_expired_data,
    )


def selection_groups():
    return {
        group_id: Group(
            group_id=group_id,
            start_object_id=group_id * 10,
            end_object_id=group_id * 10 + 9,
            distribution_id=1,
            expected_lifetime=10.0,
            variance_lifetime=0.0,
        )
        for group_id in (1, 2, 3, 99)
    }


def selection_sensor(
    *,
    available_group_ids=(1, 2, 3),
    distribution_id=1,
    mean=1.0,
    variance=0.0,
):
    return Sensor(
        sensor_id=1,
        start_detection=START,
        distribution_id=1,
        expected_value=1.0,
        variance=0.0,
        available_group_ids=available_group_ids,
        selection_distribution_id=distribution_id,
        selection_mean=mean,
        selection_variance=variance,
    )


def test_deterministic_selectivity_uses_group_position():
    sensor = selection_sensor(mean=2.0)

    selected_group = sensor.select_group(selection_groups())

    assert selected_group.group_id == 2


def test_selectivity_below_first_position_is_clamped():
    sensor = selection_sensor(mean=-100.0)

    assert sensor.select_group(selection_groups()).group_id == 1


def test_selectivity_above_last_position_is_clamped():
    sensor = selection_sensor(mean=100.0)

    assert sensor.select_group(selection_groups()).group_id == 3


def test_object_selection_is_inclusive_and_not_constant():
    random.seed(2026)
    sensor = selection_sensor()
    group = Group(
        group_id=5,
        start_object_id=10,
        end_object_id=20,
        distribution_id=1,
        expected_lifetime=10.0,
        variance_lifetime=0.0,
    )

    selected_ids = {
        sensor.choose_object_from_group(group)
        for _ in range(200)
    }

    assert selected_ids.issubset(set(range(10, 21)))
    assert len(selected_ids) > 1
    assert 10 in selected_ids
    assert 20 in selected_ids


def test_groups_outside_sensor_list_receive_zero_detections():
    random.seed(2026)
    np.random.seed(2026)
    sensor = selection_sensor(
        available_group_ids=(1, 3),
        distribution_id=4,
        mean=2.0,
        variance=100.0,
    )

    sample_size = 10_000
    counts = Counter(
        sensor.detect(selection_groups())[0]
        for _ in range(sample_size)
    )

    assert counts[2] == 0
    assert counts[99] == 0
    assert counts[1] + counts[3] == sample_size


def test_selectivity_bias_detects_target_group_more_often():
    np.random.seed(2026)
    sensor = selection_sensor(
        distribution_id=4,
        mean=2.0,
        variance=0.09,
    )

    counts = Counter(
        sensor.select_group(selection_groups()).group_id
        for _ in range(5_000)
    )

    assert counts[2] > counts[1] * 5
    assert counts[2] > counts[3] * 5


def test_empty_available_group_list_is_rejected():
    sensor = selection_sensor(available_group_ids=())

    with pytest.raises(ValueError, match="no available object groups"):
        sensor.select_group(selection_groups())


def test_invalid_group_object_range_is_rejected():
    sensor = selection_sensor()
    group = Group(
        group_id=1,
        start_object_id=20,
        end_object_id=10,
        distribution_id=1,
        expected_lifetime=10.0,
        variance_lifetime=0.0,
    )

    with pytest.raises(ValueError, match="invalid object id range"):
        sensor.choose_object_from_group(group)


def test_detection_event_records_selected_group_and_object(monkeypatch):
    config = make_config(
        end_minutes=0,
        sensor_interval=10.0,
        point_specs=[(2, 1.0, 1)],
    )
    config.groups = {
        2: Group(
            group_id=2,
            start_object_id=10,
            end_object_id=20,
            distribution_id=1,
            expected_lifetime=10.0,
            variance_lifetime=0.0,
        )
    }
    config.sensors[1].available_group_ids = (2,)
    config.sensors[1].selection_mean = 1.0

    messages, _ = run_in_memory(monkeypatch, config)

    assert len(messages) == 1
    assert messages[0]["group_id"] == 2
    assert 10 <= messages[0]["object_id"] <= 20


def test_message_traverses_processing_point(monkeypatch):
    config = make_config(
        end_minutes=2,
        sensor_interval=1.0,
        point_specs=[(2, 0.25, 1)],
    )

    messages, events = run_in_memory(monkeypatch, config)

    assert len(messages) == 3
    action_counts = Counter(event["action_id"] for event in events)
    assert action_counts == {
        EventCode.DETECTION.value: 3,
        EventCode.START_PROCESSING.value: 3,
        EventCode.END_PROCESSING.value: 2,
    }


def test_busy_point_records_waiting_and_processes_queue(monkeypatch):
    config = make_config(
        end_minutes=2.1,
        sensor_interval=0.5,
        point_specs=[(2, 1.0, 1)],
    )

    _, events = run_in_memory(monkeypatch, config)

    waiting_events = [
        event
        for event in events
        if event["action_id"] == EventCode.WAITING_IN_QUEUE.value
    ]
    assert waiting_events
    assert config.points[2].get_queue_size() >= 1


def test_expired_message_stops_before_following_point(monkeypatch):
    config = make_config(
        end_minutes=2,
        sensor_interval=10.0,
        point_specs=[(2, 1.0, 1), (3, 1.0, 1)],
        lifetime=0.5,
        process_expired_data=False,
    )

    _, events = run_in_memory(monkeypatch, config)

    assert any(
        event["node_id"] == 2
        and event["action_id"] == EventCode.EXPIRED_DATA_DROPPED.value
        for event in events
    )
    assert not any(event["node_id"] == 3 for event in events)


def test_message_expiring_during_processing_is_dropped(monkeypatch):
    config = make_config(
        end_minutes=2,
        sensor_interval=10.0,
        point_specs=[(2, 1.0, 1)],
        lifetime=0.5,
        process_expired_data=False,
    )

    _, events = run_in_memory(monkeypatch, config)

    assert any(
        event["node_id"] == 2
        and event["action_id"] == EventCode.EXPIRED_DATA_DROPPED.value
        for event in events
    )
    assert not any(
        event["node_id"] == 2
        and event["action_id"] == EventCode.END_PROCESSING.value
        for event in events
    )


def test_history_flushes_at_batch_limit(monkeypatch):
    calls = []
    monkeypatch.setattr(
        simulation_module,
        "write_dynamics",
        lambda messages, events: calls.append((list(messages), list(events))),
    )
    history = SimulationHistory(batch_size=2)

    history.record_message({"message": 1})
    history.record_event({"event": 1})

    assert calls == [([{"message": 1}], [{"event": 1}])]
    assert history.messages == []
    assert history.events == []


def test_uniform_distribution_rejects_nonpositive_support():
    with pytest.raises(ValueError, match="равномерного распределения"):
        generate_time_module.generate_time(2, expected_value=1.0, variance=1.0)


def test_normal_distribution_resamples_negative_duration(monkeypatch):
    samples = iter([-2.0, -0.5, 1.25])
    monkeypatch.setattr(
        generate_time_module.np.random,
        "normal",
        lambda mean, deviation: next(samples),
    )

    duration = generate_time_module.generate_time(
        4,
        expected_value=1.0,
        variance=1.0,
    )

    assert duration == timedelta(minutes=1.25)


def test_fixed_seed_reproduces_stochastic_simulation(monkeypatch):
    def stochastic_config():
        config = make_config(
            end_minutes=8,
            sensor_interval=1.0,
            point_specs=[(2, 0.5, 1)],
        )
        config.sensors[1].distribution_id = 3
        config.points[2].distribution_id = 3
        config.groups[1].end_object_id = 10
        return config

    random.seed(12345)
    np.random.seed(12345)
    first = run_in_memory(monkeypatch, stochastic_config())

    random.seed(12345)
    np.random.seed(12345)
    second = run_in_memory(monkeypatch, stochastic_config())

    assert first == second


def test_different_seeds_change_stochastic_simulation(monkeypatch):
    def stochastic_config():
        config = make_config(
            end_minutes=8,
            sensor_interval=1.0,
            point_specs=[(2, 0.5, 1)],
        )
        config.sensors[1].distribution_id = 3
        config.points[2].distribution_id = 3
        config.groups[1].end_object_id = 10
        return config

    random.seed(1)
    np.random.seed(1)
    first = run_in_memory(monkeypatch, stochastic_config())

    random.seed(2)
    np.random.seed(2)
    second = run_in_memory(monkeypatch, stochastic_config())

    assert first != second
