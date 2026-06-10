"""Apply the presentation-ready demo configuration to an existing database."""

import sys
from pathlib import Path

from sqlalchemy import delete, text


PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_ROOT / "src"
sys.path.insert(0, str(SRC_DIR))

from db import models as orm
from db.database import SessionLocal
from gui.configuration_service import ConfigurationService


NODE_NAMES = {
    1: "РЛС «Север-1»",
    2: "Оптический пост «Север-2»",
    3: "БПЛА-разведчик «Орион»",
    4: "РЛС «Юг-1»",
    5: "Тепловизионный пост «Юг-2»",
    6: "Мобильный комплекс «Рубеж»",
    11: "Фильтрация данных РЛС «Север-1»",
    12: "Обработка оптических данных",
    13: "Обработка данных БПЛА",
    14: "Фильтрация данных РЛС «Юг-1»",
    15: "Обработка тепловизионных данных",
    16: "Мобильный пункт «Рубеж»",
    21: "Региональный центр «Север»",
    22: "Региональный центр «Юг»",
    100: "Центральный пункт обработки данных",
}

TOPOLOGY = {
    1: 11,
    2: 12,
    3: 13,
    4: 14,
    5: 15,
    6: 16,
    11: 21,
    12: 21,
    13: 21,
    14: 22,
    15: 22,
    16: 100,
    21: 100,
    22: 100,
    100: None,
}

SENSORS = {
    1: (3, 2.2, 1.0, 4, 1.20, 0.16),
    2: (3, 3.2, 1.0, 4, 1.25, 0.16),
    3: (3, 4.0, 1.0, 4, 2.00, 0.36),
    4: (3, 2.8, 1.0, 4, 1.20, 0.16),
    5: (3, 4.0, 1.0, 4, 1.30, 0.16),
    6: (3, 5.0, 1.0, 4, 1.15, 0.16),
}

PROCESSING_POINTS = {
    11: (3, 1.0, 0.5, 1),
    12: (3, 1.2, 0.5, 1),
    13: (3, 1.4, 0.7, 1),
    14: (3, 1.1, 0.5, 1),
    15: (3, 1.5, 0.7, 1),
    16: (3, 1.0, 0.5, 1),
    21: (3, 1.5, 1.0, 2),
    22: (3, 1.6, 1.0, 1),
    100: (3, 1.1, 0.8, 3),
}

GROUPS = {
    1: ("Воздушные объекты", 1001, 1040, 1, 12.0, 0.0),
    2: ("Наземные объекты", 2001, 2035, 1, 20.0, 0.0),
    3: ("Приоритетные объекты", 3001, 3015, 1, 4.0, 0.0),
}

SENSOR_GROUPS = {
    1: (1, 3),
    2: (2, 3),
    3: (1, 2, 3),
    4: (1, 3),
    5: (2, 3),
    6: (3, 1, 2),
}


def _required(session, model, record_id: int):
    record = session.get(model, record_id)
    if record is None:
        raise RuntimeError(
            f"Required {model.__name__} record {record_id} is missing. "
            "Initialize the database with init/ddl.sql and init/dml.sql first."
        )
    return record


def apply_demo_data() -> None:
    with SessionLocal.begin() as session:
        for node_id, name in NODE_NAMES.items():
            node = _required(session, orm.Node, node_id)
            node.node_name = name
            node.next_node_id = TOPOLOGY[node_id]

        for sensor_id, values in SENSORS.items():
            sensor = _required(session, orm.Sensor, sensor_id)
            (
                sensor.distribution_id,
                sensor.intensity,
                sensor.variance,
                sensor.selection_distribution_id,
                sensor.selection_mean,
                sensor.selection_variance,
            ) = values

        for point_id, values in PROCESSING_POINTS.items():
            point = _required(session, orm.ProcessingPoint, point_id)
            (
                point.distribution_id,
                point.expected_value,
                point.variance,
                point.channels,
            ) = values

        for group_id, values in GROUPS.items():
            group = session.get(orm.GroupObject, group_id)
            if group is None:
                group = orm.GroupObject(group_id=group_id)
                session.add(group)
            (
                group.group_name,
                group.start_object_id,
                group.end_object_id,
                group.lifetime_info_distribution,
                group.lifetime_info_mean,
                group.lifetime_info_variance,
            ) = values

        session.execute(
            delete(orm.SensorGroupChoice).where(
                orm.SensorGroupChoice.sensor_id.in_(SENSOR_GROUPS)
            )
        )
        session.add_all(
            [
                orm.SensorGroupChoice(
                    sensor_id=sensor_id,
                    group_position=position,
                    group_id=group_id,
                )
                for sensor_id, group_ids in SENSOR_GROUPS.items()
                for position, group_id in enumerate(group_ids, start=1)
            ]
        )
        session.flush()
        session.execute(
            text(
                "SELECT setval("
                "'group_objects_group_id_seq', "
                "(SELECT MAX(group_id) FROM group_objects)"
                ")"
            )
        )

    service = ConfigurationService()
    service.validate()
    snapshot = service.load_snapshot()
    if tuple(sensor.name for sensor in snapshot.sensors) != tuple(
        NODE_NAMES[sensor_id] for sensor_id in SENSORS
    ):
        raise RuntimeError("Demo sensor names were not persisted correctly")
    if tuple(group.name for group in snapshot.groups[:3]) != tuple(
        values[0] for values in GROUPS.values()
    ):
        raise RuntimeError("Demo group names were not persisted correctly")

    print(
        "Demo configuration applied: "
        f"{len(snapshot.sensors)} sensors, "
        f"{len(snapshot.points)} processing points, "
        f"{len(snapshot.groups)} object groups."
    )


if __name__ == "__main__":
    apply_demo_data()
