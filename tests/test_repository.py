from datetime import datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from db.models import Base, Distribution, ActionCode
from db.config_writer import ConfigWriter
from db.repository import (
    add_distribution,
    get_all_distributions,
    get_distribution_by_name,
    delete_distribution,
    add_action_code,
    get_all_action_codes,
    delete_action_code,
    add_node,
    get_all_nodes,
    get_node_by_id,
    delete_node,
    add_sensor,
    get_all_sensors,
    get_sensor_by_id,
    update_sensor,
    delete_sensor,
    add_processing_point,
    get_all_processing_points,
    get_processing_point_by_id,
    update_processing_point,
    delete_processing_point,
    add_path,
    get_all_paths,
    get_paths_from,
    update_paths,
    delete_path,
    delete_paths_from,
    add_group,
    get_all_groups,
    get_group_by_id,
    update_group,
    delete_group,
    load_simulation_config,
)
from domain.group import Group
from domain.processing_point import ProcessingPoint
from domain.sensor import Sensor
from simulation.config import SimulationConfig
from utils.distributions import (
    DeterministicDistribution,
    ExponentialDistribution,
    NormalDistribution,
    UniformDistribution,
)


@pytest.fixture()
def engine():
    eng = create_engine("sqlite:///:memory:", echo=False)
    Base.metadata.create_all(eng)
    return eng


@pytest.fixture()
def session(engine):
    with Session(engine) as s:
        yield s


@pytest.fixture()
def seeded_session(session):
    session.add_all([
        Distribution(distribution_id=1, distribution_name="deterministic"),
        Distribution(distribution_id=2, distribution_name="uniform"),
        Distribution(distribution_id=3, distribution_name="exponential"),
        Distribution(distribution_id=4, distribution_name="normal"),
    ])
    session.add_all([
        ActionCode(action_id=1, action_name="detection"),
        ActionCode(action_id=2, action_name="waiting_in_queue"),
        ActionCode(action_id=3, action_name="start_processing"),
        ActionCode(action_id=4, action_name="end_processing"),
        ActionCode(action_id=5, action_name="expired_data_dropped"),
    ])
    session.flush()
    return session


START = datetime(2026, 1, 1, 0, 0, 0)
END   = datetime(2026, 1, 1, 2, 0, 0)


def _make_config() -> SimulationConfig:
    return SimulationConfig(
        start=START,
        end=END,
        sensors={
            1: Sensor(1, START, DeterministicDistribution(value=5.0)),
        },
        points={
            2: ProcessingPoint(2, DeterministicDistribution(value=3.0), channels=1),
            3: ProcessingPoint(3, DeterministicDistribution(value=4.0), channels=2),
        },
        paths={1: [2], 2: [3], 3: []},
        groups={
            1: Group(1, start_object_id=1, end_object_id=5,
                     distribution=DeterministicDistribution(value=30.0)),
        },
        process_expired_data=True,
    )



class TestDistributions:
    def test_add_and_delete(self, seeded_session):
        distribution = add_distribution(seeded_session, "custom")
        assert get_distribution_by_name(seeded_session, "custom") is distribution

        delete_distribution(seeded_session, distribution.distribution_id)
        seeded_session.flush()
        assert get_distribution_by_name(seeded_session, "custom") is None

    def test_get_all_returns_four(self, seeded_session):
        rows = get_all_distributions(seeded_session)
        assert len(rows) == 4

    def test_get_by_name_found(self, seeded_session):
        d = get_distribution_by_name(seeded_session, "normal")
        assert d is not None
        assert d.distribution_id == 4

    def test_get_by_name_not_found(self, seeded_session):
        assert get_distribution_by_name(seeded_session, "unknown") is None


class TestActionCodes:
    def test_add_and_delete(self, seeded_session):
        action_code = add_action_code(seeded_session, "custom_action", action_id=6)
        assert action_code in get_all_action_codes(seeded_session)

        delete_action_code(seeded_session, action_code.action_id)
        seeded_session.flush()
        assert action_code not in get_all_action_codes(seeded_session)

    def test_get_all_returns_five(self, seeded_session):
        rows = get_all_action_codes(seeded_session)
        assert len(rows) == 5


class TestNodeCRUD:
    def test_add_and_delete(self, seeded_session):
        node = add_node(seeded_session, node_type="custom")
        assert get_node_by_id(seeded_session, node.node_id) is node

        delete_node(seeded_session, node.node_id)
        seeded_session.flush()
        assert get_node_by_id(seeded_session, node.node_id) is None


class TestConfigWriter:
    def test_writes_nodes(self, seeded_session):
        ConfigWriter(seeded_session).write(_make_config())
        nodes = get_all_nodes(seeded_session)
        node_ids = {n.node_id for n in nodes}
        assert {1, 2, 3} == node_ids

    def test_writes_sensors(self, seeded_session):
        ConfigWriter(seeded_session).write(_make_config())
        sensors = get_all_sensors(seeded_session)
        assert len(sensors) == 1
        assert sensors[0].sensor_id == 1
        assert sensors[0].intensity == 5.0

    def test_writes_processing_points(self, seeded_session):
        ConfigWriter(seeded_session).write(_make_config())
        points = get_all_processing_points(seeded_session)
        assert len(points) == 2
        by_id = {p.point_id: p for p in points}
        assert by_id[2].channels == 1
        assert by_id[3].channels == 2

    def test_writes_paths(self, seeded_session):
        ConfigWriter(seeded_session).write(_make_config())
        paths = get_all_paths(seeded_session)
        pairs = {(p.source_id, p.target_id) for p in paths}
        assert pairs == {(1, 2), (2, 3)}

    def test_writes_groups(self, seeded_session):
        ConfigWriter(seeded_session).write(_make_config())
        groups = get_all_groups(seeded_session)
        assert len(groups) == 1
        assert groups[0].lifetime_info_mean == 30.0

    def test_idempotent_double_write(self, seeded_session):
        writer = ConfigWriter(seeded_session)
        writer.write(_make_config())
        seeded_session.flush()
        writer.write(_make_config())
        seeded_session.flush()
        assert len(get_all_sensors(seeded_session)) == 1
        assert len(get_all_paths(seeded_session)) == 2


class TestSensorCRUD:
    @pytest.fixture(autouse=True)
    def setup(self, seeded_session):
        ConfigWriter(seeded_session).write(_make_config())
        self.s = seeded_session

    def test_get_by_id(self):
        assert get_sensor_by_id(self.s, 1) is not None

    def test_add_creates_sensor_node(self):
        sensor = add_sensor(
            self.s,
            sensor_name="new_sensor",
            distribution_id=1,
            intensity=4.0,
            variance=0.0,
        )
        assert get_sensor_by_id(self.s, sensor.sensor_id) is sensor
        assert get_node_by_id(self.s, sensor.sensor_id).node_type == "sensor"

    def test_get_by_id_missing(self):
        assert get_sensor_by_id(self.s, 999) is None

    def test_update_intensity(self):
        update_sensor(self.s, 1, intensity=10.0)
        self.s.flush()
        assert get_sensor_by_id(self.s, 1).intensity == 10.0

    def test_update_variance(self):
        update_sensor(self.s, 1, variance=2.5)
        self.s.flush()
        assert get_sensor_by_id(self.s, 1).variance == 2.5

    def test_update_name(self):
        update_sensor(self.s, 1, sensor_name="renamed")
        self.s.flush()
        assert get_sensor_by_id(self.s, 1).sensor_name == "renamed"

    def test_update_distribution(self):
        update_sensor(self.s, 1, distribution_id=2)
        self.s.flush()
        assert get_sensor_by_id(self.s, 1).distribution_id == 2

    def test_delete(self):
        delete_sensor(self.s, 1)
        self.s.flush()
        assert get_sensor_by_id(self.s, 1) is None
        assert get_node_by_id(self.s, 1) is None
        assert get_paths_from(self.s, 1) == []


class TestProcessingPointCRUD:
    @pytest.fixture(autouse=True)
    def setup(self, seeded_session):
        ConfigWriter(seeded_session).write(_make_config())
        self.s = seeded_session

    def test_get_by_id(self):
        assert get_processing_point_by_id(self.s, 2) is not None

    def test_add_creates_processing_point_node(self):
        point = add_processing_point(
            self.s,
            point_name="new_point",
            distribution_id=1,
            expected_value=7.0,
            variance=0.0,
            channels=2,
        )
        assert get_processing_point_by_id(self.s, point.point_id) is point
        assert get_node_by_id(self.s, point.point_id).node_type == "processing_point"

    def test_update_channels(self):
        update_processing_point(self.s, 2, channels=3)
        self.s.flush()
        assert get_processing_point_by_id(self.s, 2).channels == 3

    def test_update_expected_value(self):
        update_processing_point(self.s, 2, expected_value=7.0)
        self.s.flush()
        assert get_processing_point_by_id(self.s, 2).expected_value == 7.0

    def test_update_variance(self):
        update_processing_point(self.s, 3, variance=1.5)
        self.s.flush()
        assert get_processing_point_by_id(self.s, 3).variance == 1.5

    def test_update_distribution(self):
        update_processing_point(self.s, 2, distribution_id=3)
        self.s.flush()
        assert get_processing_point_by_id(self.s, 2).distribution_id == 3

    def test_delete(self):
        delete_processing_point(self.s, 2)
        self.s.flush()
        assert get_processing_point_by_id(self.s, 2) is None
        assert get_node_by_id(self.s, 2) is None
        assert get_paths_from(self.s, 2) == []


class TestPathsCRUD:
    @pytest.fixture(autouse=True)
    def setup(self, seeded_session):
        ConfigWriter(seeded_session).write(_make_config())
        self.s = seeded_session

    def test_get_paths_from(self):
        paths = get_paths_from(self.s, 1)
        assert len(paths) == 1
        assert paths[0].target_id == 2

    def test_add_and_delete_one_path(self):
        path = add_path(self.s, source_id=1, target_id=3)
        assert path in get_paths_from(self.s, 1)

        delete_path(self.s, path.path_id)
        self.s.flush()
        assert path not in get_paths_from(self.s, 1)

    def test_update_paths_replaces(self):
        update_paths(self.s, 1, [3])
        self.s.flush()
        targets = {p.target_id for p in get_paths_from(self.s, 1)}
        assert targets == {3}

    def test_update_paths_to_empty(self):
        update_paths(self.s, 1, [])
        self.s.flush()
        assert get_paths_from(self.s, 1) == []

    def test_delete_paths_from(self):
        delete_paths_from(self.s, 2)
        self.s.flush()
        assert get_paths_from(self.s, 2) == []


class TestGroupCRUD:
    @pytest.fixture(autouse=True)
    def setup(self, seeded_session):
        ConfigWriter(seeded_session).write(_make_config())
        self.s = seeded_session

    def test_get_by_id(self):
        assert get_group_by_id(self.s, 1) is not None

    def test_add(self):
        group = add_group(
            self.s,
            group_name="new_group",
            lifetime_info_distribution=1,
            lifetime_info_mean=45.0,
            lifetime_info_variance=0.0,
        )
        assert get_group_by_id(self.s, group.group_id) is group

    def test_update_mean(self):
        update_group(self.s, 1, lifetime_info_mean=60.0)
        self.s.flush()
        assert get_group_by_id(self.s, 1).lifetime_info_mean == 60.0

    def test_update_variance(self):
        update_group(self.s, 1, lifetime_info_variance=5.0)
        self.s.flush()
        assert get_group_by_id(self.s, 1).lifetime_info_variance == 5.0

    def test_update_distribution(self):
        update_group(self.s, 1, lifetime_info_distribution=2)
        self.s.flush()
        assert get_group_by_id(self.s, 1).lifetime_info_distribution == 2

    def test_update_name(self):
        update_group(self.s, 1, group_name="renamed_group")
        self.s.flush()
        assert get_group_by_id(self.s, 1).group_name == "renamed_group"

    def test_delete(self):
        delete_group(self.s, 1)
        self.s.flush()
        assert get_group_by_id(self.s, 1) is None


class TestLoadSimulationConfig:
    @pytest.fixture(autouse=True)
    def setup(self, seeded_session):
        ConfigWriter(seeded_session).write(_make_config())
        seeded_session.flush()
        self.s = seeded_session

    def test_returns_simulation_config(self):
        cfg = load_simulation_config(self.s, START, END)
        assert isinstance(cfg, SimulationConfig)

    def test_sensors_match(self):
        cfg = load_simulation_config(self.s, START, END)
        assert 1 in cfg.sensors
        assert isinstance(cfg.sensors[1].distribution, DeterministicDistribution)
        assert cfg.sensors[1].distribution.value == 5.0

    def test_points_match(self):
        cfg = load_simulation_config(self.s, START, END)
        assert cfg.points[2].channels == 1
        assert cfg.points[3].channels == 2
        assert cfg.points[2].distribution.value == 3.0

    def test_paths_match(self):
        cfg = load_simulation_config(self.s, START, END)
        assert 2 in cfg.paths[1]
        assert 3 in cfg.paths[2]

    def test_groups_match(self):
        cfg = load_simulation_config(self.s, START, END)
        assert 1 in cfg.groups
        assert cfg.groups[1].distribution.value == 30.0

    def test_process_expired_data_flag(self):
        cfg = load_simulation_config(self.s, START, END, process_expired_data=False)
        assert cfg.process_expired_data is False

    def test_start_end_preserved(self):
        cfg = load_simulation_config(self.s, START, END)
        assert cfg.start == START
        assert cfg.end == END

    def test_config_is_runnable(self):
        from simulation.engine import SimulationEngine
        from simulation.history import SimulationHistory
        from simulation.events.base_event import Event

        Event.event_count = 0

        cfg = load_simulation_config(self.s, START, END)

        class _Sink:
            def write(self, _): pass

        engine = SimulationEngine(cfg, SimulationHistory(writer=_Sink()))
        engine.run_simulation()

    def test_config_reflects_updates(self):
        update_processing_point(self.s, 2, channels=5)
        self.s.flush()
        cfg = load_simulation_config(self.s, START, END)
        assert cfg.points[2].channels == 5

    def test_config_reflects_distribution_change(self):
        update_sensor(self.s, 1, distribution_id=3, intensity=2.0)
        self.s.flush()
        cfg = load_simulation_config(self.s, START, END)
        assert isinstance(cfg.sensors[1].distribution, ExponentialDistribution)
        assert cfg.sensors[1].distribution.mean == 2.0
