from datetime import datetime, timedelta

import pytest
from sqlalchemy import create_engine, event, update
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from db import models as orm
from db.database import Base
from db.load_config import load_sensors
from gui.configuration_service import (
    ConfigurationError,
    ConfigurationInUseError,
    ConfigurationSnapshot,
    ConfigurationService,
    DistributionRecord,
    GroupRecord,
    ProcessingPointRecord,
    SensorRecord,
    validate_snapshot,
)


def make_service():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    with session_factory.begin() as session:
        session.add_all(
            [
                orm.Distribution(
                    distribution_id=1,
                    distribution_name="Детерминированное",
                ),
                orm.Distribution(
                    distribution_id=3,
                    distribution_name="Экспоненциальное",
                ),
                orm.NodeType(node_type_id=1, node_type_name="sensor"),
                orm.NodeType(node_type_id=2, node_type_name="processing_point"),
                orm.ActionCode(action_id=1, action_name="DETECTION"),
            ]
        )
    return ConfigurationService(session_factory), session_factory


def test_crud_and_validation():
    service, _ = make_service()
    terminal_id = service.add_processing_point(
        name="ЦПОД",
        next_node_id=None,
        distribution_id=3,
        expected_value=1.0,
        variance=1.0,
        channels=2,
    )
    sensor_id = service.add_sensor(
        name="Датчик",
        next_node_id=terminal_id,
        distribution_id=3,
        intensity=2.5,
        variance=1.0,
    )
    group_id = service.add_group(
        name="Объекты",
        start_object_id=1,
        end_object_id=20,
        distribution_id=1,
        lifetime_mean=10.0,
        lifetime_variance=0.0,
    )

    snapshot = service.load_snapshot()
    assert snapshot.sensors[0].sensor_id == sensor_id
    assert snapshot.sensors[0].next_node_name == "ЦПОД"
    assert snapshot.points[0].point_id == terminal_id
    assert snapshot.groups[0].group_id == group_id
    service.validate()

    service.delete_node(terminal_id)
    assert service.load_snapshot().sensors[0].next_node_id is None

    service.delete_group(group_id)
    assert service.load_snapshot().groups == ()


def test_sensor_selectivity_and_group_order_are_persisted():
    service, _ = make_service()
    point_id = service.add_processing_point(
        name="ЦПОД",
        next_node_id=None,
        distribution_id=1,
        expected_value=1.0,
        variance=0.0,
        channels=1,
    )
    first_group_id = service.add_group(
        name="Первая",
        start_object_id=1,
        end_object_id=10,
        distribution_id=1,
        lifetime_mean=10.0,
        lifetime_variance=0.0,
    )
    second_group_id = service.add_group(
        name="Вторая",
        start_object_id=11,
        end_object_id=20,
        distribution_id=1,
        lifetime_mean=10.0,
        lifetime_variance=0.0,
    )

    sensor_id = service.add_sensor(
        name="Датчик",
        next_node_id=point_id,
        distribution_id=1,
        intensity=1.0,
        variance=0.0,
        available_group_ids=(second_group_id, first_group_id),
        selection_distribution_id=1,
        selection_mean=2.0,
        selection_variance=0.0,
    )

    sensor = service.load_snapshot().sensors[0]
    assert sensor.available_group_ids == (
        second_group_id,
        first_group_id,
    )
    assert sensor.selection_distribution_id == 1
    assert sensor.selection_mean == 2.0
    assert sensor.selection_variance == 0.0
    with service.session_factory() as session:
        loaded_sensor = load_sensors(
            session,
            datetime(2026, 1, 1),
        )[sensor_id]
    assert loaded_sensor.available_group_ids == (
        second_group_id,
        first_group_id,
    )
    assert loaded_sensor.selection_mean == 2.0
    service.validate()


def test_validation_detects_cycle():
    service, session_factory = make_service()
    first_id = service.add_processing_point(
        name="Первый",
        next_node_id=None,
        distribution_id=3,
        expected_value=1.0,
        variance=0.0,
        channels=1,
    )
    second_id = service.add_processing_point(
        name="Второй",
        next_node_id=first_id,
        distribution_id=3,
        expected_value=1.0,
        variance=0.0,
        channels=1,
    )
    service.add_sensor(
        name="Датчик",
        next_node_id=first_id,
        distribution_id=3,
        intensity=1.0,
        variance=0.0,
    )
    service.add_group(
        name="Группа",
        start_object_id=1,
        end_object_id=1,
        distribution_id=1,
        lifetime_mean=1.0,
        lifetime_variance=0.0,
    )
    with session_factory.begin() as session:
        session.execute(
            update(orm.Node)
            .where(orm.Node.node_id == first_id)
            .values(next_node_id=second_id)
        )

    try:
        service.validate()
    except ConfigurationError as error:
        assert "цикл" in str(error)
    else:
        raise AssertionError("Циклический маршрут должен быть отклонён")


def test_input_validation():
    service, _ = make_service()

    try:
        service.add_group(
            name="Группа",
            start_object_id=10,
            end_object_id=1,
            distribution_id=1,
            lifetime_mean=1.0,
            lifetime_variance=0.0,
        )
    except ConfigurationError as error:
        assert "Начальный" in str(error)
    else:
        raise AssertionError("Неверный диапазон должен быть отклонён")

    with pytest.raises(ConfigurationError, match="равномерного распределения"):
        service.add_processing_point(
            name="Некорректный пункт",
            next_node_id=None,
            distribution_id=2,
            expected_value=1.0,
            variance=1.0,
            channels=1,
        )


def test_configuration_in_use_requires_clearing_results():
    service, session_factory = make_service()
    point_id = service.add_processing_point(
        name="ЦПОД",
        next_node_id=None,
        distribution_id=3,
        expected_value=1.0,
        variance=0.0,
        channels=1,
    )
    sensor_id = service.add_sensor(
        name="Датчик",
        next_node_id=point_id,
        distribution_id=3,
        intensity=1.0,
        variance=0.0,
    )
    group_id = service.add_group(
        name="Группа",
        start_object_id=1,
        end_object_id=1,
        distribution_id=1,
        lifetime_mean=1.0,
        lifetime_variance=0.0,
    )
    now = datetime(2026, 5, 6, 10)
    with session_factory.begin() as session:
        session.add(
            orm.Message(
                message_id=1,
                group_id=group_id,
                object_id=1,
                sensor_id=sensor_id,
                trigger_number=1,
                detection_time=now,
                relevance_time=now + timedelta(minutes=1),
            )
        )
        session.add(
            orm.MessageEvent(
                event_id=1,
                message_id=1,
                node_id=sensor_id,
                action_id=1,
                action_time=now,
            )
        )

    with pytest.raises(ConfigurationInUseError):
        service.delete_node(sensor_id)

    service.clear_results()
    service.delete_node(sensor_id)
    assert service.load_snapshot().sensors == ()


def valid_snapshot() -> ConfigurationSnapshot:
    distribution = DistributionRecord(1, "Детерминированное")
    central = ProcessingPointRecord(
        point_id=100,
        name="ЦПОД",
        next_node_id=None,
        next_node_name=None,
        distribution_id=1,
        distribution_name=distribution.name,
        expected_value=1.0,
        variance=0.0,
        channels=2,
    )
    aggregator = ProcessingPointRecord(
        point_id=10,
        name="Агрегатор",
        next_node_id=central.point_id,
        next_node_name=central.name,
        distribution_id=1,
        distribution_name=distribution.name,
        expected_value=1.0,
        variance=0.0,
        channels=1,
    )
    sensors = (
        SensorRecord(
            sensor_id=1,
            name="Датчик 1",
            next_node_id=aggregator.point_id,
            next_node_name=aggregator.name,
            distribution_id=1,
            distribution_name=distribution.name,
            intensity=1.0,
            variance=0.0,
            available_group_ids=(1,),
        ),
        SensorRecord(
            sensor_id=2,
            name="Датчик 2",
            next_node_id=aggregator.point_id,
            next_node_name=aggregator.name,
            distribution_id=1,
            distribution_name=distribution.name,
            intensity=1.0,
            variance=0.0,
            available_group_ids=(1,),
        ),
    )
    group = GroupRecord(
        group_id=1,
        name="Группа",
        start_object_id=1,
        end_object_id=10,
        distribution_id=1,
        distribution_name=distribution.name,
        lifetime_mean=10.0,
        lifetime_variance=0.0,
    )
    return ConfigurationSnapshot(
        distributions=(distribution,),
        sensors=sensors,
        points=(aggregator, central),
        groups=(group,),
    )


def replace_snapshot(snapshot, **changes):
    values = {
        "distributions": snapshot.distributions,
        "sensors": snapshot.sensors,
        "points": snapshot.points,
        "groups": snapshot.groups,
    }
    values.update(changes)
    return ConfigurationSnapshot(**values)


def replace_point(point, **changes):
    values = {
        "point_id": point.point_id,
        "name": point.name,
        "next_node_id": point.next_node_id,
        "next_node_name": point.next_node_name,
        "distribution_id": point.distribution_id,
        "distribution_name": point.distribution_name,
        "expected_value": point.expected_value,
        "variance": point.variance,
        "channels": point.channels,
    }
    values.update(changes)
    return ProcessingPointRecord(**values)


def test_validation_allows_hierarchical_flow_merging():
    validate_snapshot(valid_snapshot())


def test_validation_requires_exactly_one_central_point():
    snapshot = valid_snapshot()
    aggregator, central = snapshot.points
    second_terminal = replace_point(
        aggregator,
        point_id=20,
        name="Второй конечный пункт",
        next_node_id=None,
        next_node_name=None,
    )

    with pytest.raises(ConfigurationError, match="ровно один центральный"):
        validate_snapshot(
            replace_snapshot(snapshot, points=(aggregator, central, second_terminal))
        )


def test_validation_rejects_incoming_link_to_sensor():
    snapshot = valid_snapshot()
    aggregator, central = snapshot.points
    invalid_aggregator = replace_point(
        aggregator,
        next_node_id=snapshot.sensors[0].sensor_id,
        next_node_name=snapshot.sensors[0].name,
    )

    with pytest.raises(ConfigurationError) as error:
        validate_snapshot(
            replace_snapshot(snapshot, points=(invalid_aggregator, central))
        )

    assert "не может иметь входящие связи" in str(error.value)
    assert "только в другой пункт обработки" in str(error.value)


def test_validation_requires_every_route_to_reach_central_point():
    snapshot = valid_snapshot()
    aggregator, central = snapshot.points
    invalid_aggregator = replace_point(
        aggregator,
        next_node_id=999,
        next_node_name="Неизвестный узел",
    )

    with pytest.raises(ConfigurationError) as error:
        validate_snapshot(
            replace_snapshot(snapshot, points=(invalid_aggregator, central))
        )

    assert "только в другой пункт обработки" in str(error.value)
    assert "неизвестный узел" in str(error.value)


@pytest.mark.parametrize(
    ("field", "message"),
    [
        ("sensors", "хотя бы один датчик"),
        ("points", "хотя бы один пункт обработки"),
        ("groups", "хотя бы одна группа объектов"),
    ],
)
def test_validation_requires_all_system_components(field, message):
    snapshot = valid_snapshot()

    with pytest.raises(ConfigurationError, match=message):
        validate_snapshot(replace_snapshot(snapshot, **{field: ()}))
