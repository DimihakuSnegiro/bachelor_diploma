from dataclasses import dataclass
from math import sqrt

from sqlalchemy import delete, func, select, update

from db import models as orm
from db.database import SessionLocal


class ConfigurationError(ValueError):
    pass


class ConfigurationInUseError(ConfigurationError):
    pass


@dataclass(frozen=True)
class DistributionRecord:
    distribution_id: int
    name: str


@dataclass(frozen=True)
class NodeChoice:
    node_id: int
    name: str


@dataclass(frozen=True)
class SensorRecord:
    sensor_id: int
    name: str
    next_node_id: int | None
    next_node_name: str | None
    distribution_id: int
    distribution_name: str
    intensity: float
    variance: float
    selection_distribution_id: int = 1
    selection_distribution_name: str = ""
    selection_mean: float = 1.0
    selection_variance: float = 0.0
    available_group_ids: tuple[int, ...] = ()


@dataclass(frozen=True)
class ProcessingPointRecord:
    point_id: int
    name: str
    next_node_id: int | None
    next_node_name: str | None
    distribution_id: int
    distribution_name: str
    expected_value: float
    variance: float
    channels: int


@dataclass(frozen=True)
class GroupRecord:
    group_id: int
    name: str
    start_object_id: int
    end_object_id: int
    distribution_id: int
    distribution_name: str
    lifetime_mean: float
    lifetime_variance: float


@dataclass(frozen=True)
class ConfigurationSnapshot:
    distributions: tuple[DistributionRecord, ...]
    sensors: tuple[SensorRecord, ...]
    points: tuple[ProcessingPointRecord, ...]
    groups: tuple[GroupRecord, ...]

    @property
    def point_choices(self) -> tuple[NodeChoice, ...]:
        return tuple(NodeChoice(point.point_id, point.name) for point in self.points)


class ConfigurationService:
    def __init__(self, session_factory=SessionLocal):
        self.session_factory = session_factory

    def load_snapshot(self) -> ConfigurationSnapshot:
        with self.session_factory() as session:
            distributions = session.execute(
                select(orm.Distribution).order_by(orm.Distribution.distribution_id)
            ).scalars().all()
            nodes = session.execute(select(orm.Node)).scalars().all()
            sensors = session.execute(
                select(orm.Sensor).order_by(orm.Sensor.sensor_id)
            ).scalars().all()
            points = session.execute(
                select(orm.ProcessingPoint).order_by(orm.ProcessingPoint.point_id)
            ).scalars().all()
            groups = session.execute(
                select(orm.GroupObject).order_by(orm.GroupObject.group_id)
            ).scalars().all()
            group_choices = session.execute(
                select(orm.SensorGroupChoice).order_by(
                    orm.SensorGroupChoice.sensor_id,
                    orm.SensorGroupChoice.group_position,
                )
            ).scalars().all()

        node_by_id = {node.node_id: node for node in nodes}
        distribution_by_id = {
            distribution.distribution_id: distribution
            for distribution in distributions
        }
        group_ids_by_sensor: dict[int, list[int]] = {}
        for choice in group_choices:
            group_ids_by_sensor.setdefault(choice.sensor_id, []).append(
                choice.group_id
            )

        def distribution_name(distribution_id: int) -> str:
            distribution = distribution_by_id.get(distribution_id)
            return distribution.distribution_name if distribution else str(distribution_id)

        def next_node_name(next_node_id: int | None) -> str | None:
            node = node_by_id.get(next_node_id)
            return node.node_name if node else None

        return ConfigurationSnapshot(
            distributions=tuple(
                DistributionRecord(
                    distribution_id=distribution.distribution_id,
                    name=distribution.distribution_name,
                )
                for distribution in distributions
            ),
            sensors=tuple(
                SensorRecord(
                    sensor_id=sensor.sensor_id,
                    name=node_by_id[sensor.sensor_id].node_name,
                    next_node_id=node_by_id[sensor.sensor_id].next_node_id,
                    next_node_name=next_node_name(
                        node_by_id[sensor.sensor_id].next_node_id
                    ),
                    distribution_id=sensor.distribution_id,
                    distribution_name=distribution_name(sensor.distribution_id),
                    intensity=sensor.intensity,
                    variance=sensor.variance,
                    selection_distribution_id=(
                        sensor.selection_distribution_id
                    ),
                    selection_distribution_name=distribution_name(
                        sensor.selection_distribution_id
                    ),
                    selection_mean=sensor.selection_mean,
                    selection_variance=sensor.selection_variance,
                    available_group_ids=tuple(
                        group_ids_by_sensor.get(sensor.sensor_id, ())
                    ),
                )
                for sensor in sensors
            ),
            points=tuple(
                ProcessingPointRecord(
                    point_id=point.point_id,
                    name=node_by_id[point.point_id].node_name,
                    next_node_id=node_by_id[point.point_id].next_node_id,
                    next_node_name=next_node_name(
                        node_by_id[point.point_id].next_node_id
                    ),
                    distribution_id=point.distribution_id,
                    distribution_name=distribution_name(point.distribution_id),
                    expected_value=point.expected_value,
                    variance=point.variance,
                    channels=point.channels,
                )
                for point in points
            ),
            groups=tuple(
                GroupRecord(
                    group_id=group.group_id,
                    name=group.group_name,
                    start_object_id=group.start_object_id,
                    end_object_id=group.end_object_id,
                    distribution_id=group.lifetime_info_distribution,
                    distribution_name=distribution_name(
                        group.lifetime_info_distribution
                    ),
                    lifetime_mean=group.lifetime_info_mean,
                    lifetime_variance=group.lifetime_info_variance,
                )
                for group in groups
            ),
        )

    def add_sensor(
        self,
        *,
        name: str,
        next_node_id: int,
        distribution_id: int,
        intensity: float,
        variance: float,
        selection_distribution_id: int = 1,
        selection_mean: float = 1.0,
        selection_variance: float = 0.0,
        available_group_ids: tuple[int, ...] | list[int] | None = None,
    ) -> int:
        self._validate_name(name)
        _validate_time_distribution(
            distribution_id,
            intensity,
            variance,
            "Параметры датчика",
        )
        _validate_selection_distribution(
            selection_distribution_id,
            selection_mean,
            selection_variance,
            "Параметры селективности датчика",
        )

        with self.session_factory() as session:
            with session.begin():
                node_type_id = self._node_type_id(session, "sensor")
                self._require_distribution(session, distribution_id)
                self._require_distribution(
                    session,
                    selection_distribution_id,
                )
                self._require_processing_point(session, next_node_id)
                selected_group_ids = self._resolve_available_group_ids(
                    session,
                    available_group_ids,
                )
                node = orm.Node(
                    node_name=name.strip(),
                    node_type_id=node_type_id,
                    next_node_id=next_node_id,
                )
                session.add(node)
                session.flush()
                session.add(
                    orm.Sensor(
                        sensor_id=node.node_id,
                        distribution_id=distribution_id,
                        intensity=intensity,
                        variance=variance,
                        selection_distribution_id=selection_distribution_id,
                        selection_mean=selection_mean,
                        selection_variance=selection_variance,
                    )
                )
                session.flush()
                session.add_all(
                    [
                        orm.SensorGroupChoice(
                            sensor_id=node.node_id,
                            group_position=position,
                            group_id=group_id,
                        )
                        for position, group_id in enumerate(
                            selected_group_ids,
                            start=1,
                        )
                    ]
                )
                return node.node_id

    def add_processing_point(
        self,
        *,
        name: str,
        next_node_id: int | None,
        distribution_id: int,
        expected_value: float,
        variance: float,
        channels: int,
    ) -> int:
        self._validate_name(name)
        _validate_time_distribution(
            distribution_id,
            expected_value,
            variance,
            "Параметры пункта обработки",
        )
        if channels < 1:
            raise ConfigurationError("Количество каналов должно быть не меньше 1")

        with self.session_factory() as session:
            with session.begin():
                node_type_id = self._node_type_id(session, "processing_point")
                self._require_distribution(session, distribution_id)
                if next_node_id is not None:
                    self._require_processing_point(session, next_node_id)
                node = orm.Node(
                    node_name=name.strip(),
                    node_type_id=node_type_id,
                    next_node_id=next_node_id,
                )
                session.add(node)
                session.flush()
                session.add(
                    orm.ProcessingPoint(
                        point_id=node.node_id,
                        distribution_id=distribution_id,
                        expected_value=expected_value,
                        variance=variance,
                        channels=channels,
                    )
                )
                return node.node_id

    def add_group(
        self,
        *,
        name: str,
        start_object_id: int,
        end_object_id: int,
        distribution_id: int,
        lifetime_mean: float,
        lifetime_variance: float,
    ) -> int:
        self._validate_name(name)
        if start_object_id > end_object_id:
            raise ConfigurationError(
                "Начальный идентификатор объекта не может быть больше конечного"
            )
        _validate_time_distribution(
            distribution_id,
            lifetime_mean,
            lifetime_variance,
            "Параметры срока актуальности",
        )

        with self.session_factory() as session:
            with session.begin():
                self._require_distribution(session, distribution_id)
                group = orm.GroupObject(
                    group_name=name.strip(),
                    start_object_id=start_object_id,
                    end_object_id=end_object_id,
                    lifetime_info_distribution=distribution_id,
                    lifetime_info_mean=lifetime_mean,
                    lifetime_info_variance=lifetime_variance,
                )
                session.add(group)
                session.flush()
                self._attach_group_to_sensors_without_choices(
                    session,
                    group.group_id,
                )
                return group.group_id

    def delete_node(self, node_id: int) -> None:
        with self.session_factory() as session:
            with session.begin():
                node = session.get(orm.Node, node_id)
                if node is None:
                    raise ConfigurationError(f"Узел {node_id} не найден")

                messages_count = session.scalar(
                    select(func.count())
                    .select_from(orm.Message)
                    .where(orm.Message.sensor_id == node_id)
                )
                events_count = session.scalar(
                    select(func.count())
                    .select_from(orm.MessageEvent)
                    .where(orm.MessageEvent.node_id == node_id)
                )
                if messages_count or events_count:
                    raise ConfigurationInUseError(
                        "Узел используется результатами моделирования. "
                        "Сначала очистите результаты."
                    )

                session.execute(
                    update(orm.Node)
                    .where(orm.Node.next_node_id == node_id)
                    .values(next_node_id=None)
                )
                sensor = session.get(orm.Sensor, node_id)
                point = session.get(orm.ProcessingPoint, node_id)
                if sensor is not None:
                    session.execute(
                        delete(orm.SensorGroupChoice).where(
                            orm.SensorGroupChoice.sensor_id == node_id
                        )
                    )
                    session.delete(sensor)
                if point is not None:
                    session.delete(point)
                session.flush()
                session.delete(node)

    def delete_group(self, group_id: int) -> None:
        with self.session_factory() as session:
            with session.begin():
                group = session.get(orm.GroupObject, group_id)
                if group is None:
                    raise ConfigurationError(f"Группа {group_id} не найдена")
                messages_count = session.scalar(
                    select(func.count())
                    .select_from(orm.Message)
                    .where(orm.Message.group_id == group_id)
                )
                if messages_count:
                    raise ConfigurationInUseError(
                        "Группа используется результатами моделирования. "
                        "Сначала очистите результаты."
                    )
                session.execute(
                    delete(orm.SensorGroupChoice).where(
                        orm.SensorGroupChoice.group_id == group_id
                    )
                )
                session.delete(group)

    def clear_results(self) -> None:
        with self.session_factory() as session:
            with session.begin():
                session.execute(delete(orm.MessageEvent))
                session.execute(delete(orm.Message))

    def validate(self) -> None:
        validate_snapshot(self.load_snapshot())

    @staticmethod
    def _validate_name(name: str) -> None:
        if not name or not name.strip():
            raise ConfigurationError("Название не может быть пустым")

    @staticmethod
    def _node_type_id(session, name: str) -> int:
        node_type = session.execute(
            select(orm.NodeType).where(orm.NodeType.node_type_name == name)
        ).scalar_one_or_none()
        if node_type is None:
            raise ConfigurationError(f"В БД отсутствует тип узла {name!r}")
        return node_type.node_type_id

    @staticmethod
    def _require_distribution(session, distribution_id: int) -> None:
        if session.get(orm.Distribution, distribution_id) is None:
            raise ConfigurationError(
                f"Распределение {distribution_id} не найдено"
            )

    @staticmethod
    def _require_processing_point(session, point_id: int) -> None:
        if session.get(orm.ProcessingPoint, point_id) is None:
            raise ConfigurationError(f"Пункт обработки {point_id} не найден")

    @staticmethod
    def _resolve_available_group_ids(
        session,
        available_group_ids: tuple[int, ...] | list[int] | None,
    ) -> tuple[int, ...]:
        if available_group_ids is None:
            return tuple(
                session.execute(
                    select(orm.GroupObject.group_id).order_by(
                        orm.GroupObject.group_id
                    )
                ).scalars()
            )

        group_ids = tuple(available_group_ids)
        if not group_ids:
            raise ConfigurationError(
                "Список доступных датчику групп не может быть пустым"
            )
        if len(group_ids) != len(set(group_ids)):
            raise ConfigurationError(
                "Список доступных датчику групп содержит повторяющиеся ID"
            )

        existing_group_ids = set(
            session.execute(
                select(orm.GroupObject.group_id).where(
                    orm.GroupObject.group_id.in_(group_ids)
                )
            ).scalars()
        )
        missing_group_ids = [
            group_id
            for group_id in group_ids
            if group_id not in existing_group_ids
        ]
        if missing_group_ids:
            raise ConfigurationError(
                "Группы не найдены: "
                f"{', '.join(map(str, missing_group_ids))}"
            )
        return group_ids

    @staticmethod
    def _attach_group_to_sensors_without_choices(
        session,
        group_id: int,
    ) -> None:
        sensor_ids = session.execute(
            select(orm.Sensor.sensor_id)
            .outerjoin(
                orm.SensorGroupChoice,
                orm.SensorGroupChoice.sensor_id == orm.Sensor.sensor_id,
            )
            .group_by(orm.Sensor.sensor_id)
            .having(func.count(orm.SensorGroupChoice.group_id) == 0)
        ).scalars()
        session.add_all(
            [
                orm.SensorGroupChoice(
                    sensor_id=sensor_id,
                    group_position=1,
                    group_id=group_id,
                )
                for sensor_id in sensor_ids
            ]
        )


def validate_snapshot(snapshot: ConfigurationSnapshot) -> None:
    errors: list[str] = []

    if not snapshot.sensors:
        errors.append("должен быть задан хотя бы один датчик")
    if not snapshot.points:
        errors.append("должен быть задан хотя бы один пункт обработки")
    if not snapshot.groups:
        errors.append("должна быть задана хотя бы одна группа объектов")

    points = {point.point_id: point for point in snapshot.points}
    group_ids = {group.group_id for group in snapshot.groups}
    sensor_ids = {sensor.sensor_id for sensor in snapshot.sensors}
    duplicated_node_ids = sensor_ids.intersection(points)
    if duplicated_node_ids:
        errors.append(
            "один узел не может одновременно быть датчиком и пунктом обработки "
            f"(ID: {', '.join(map(str, sorted(duplicated_node_ids)))})"
        )

    for group in snapshot.groups:
        if group.start_object_id > group.end_object_id:
            errors.append(
                f"У группы «{group.name}» неверно задан диапазон объектов"
            )
        distribution_error = _time_distribution_error(
            group.distribution_id,
            group.lifetime_mean,
            group.lifetime_variance,
        )
        if distribution_error:
            errors.append(
                f"у группы «{group.name}» {distribution_error}"
            )

    central_points = [
        point for point in snapshot.points if point.next_node_id is None
    ]
    central_point_id: int | None = None
    if len(central_points) != 1:
        errors.append(
            "должен существовать ровно один центральный пункт обработки "
            "без следующего узла"
        )
    else:
        central_point_id = central_points[0].point_id

    for point in snapshot.points:
        distribution_error = _time_distribution_error(
            point.distribution_id,
            point.expected_value,
            point.variance,
        )
        if distribution_error or point.channels < 1:
            errors.append(
                f"у пункта «{point.name}» "
                f"{distribution_error or 'число каналов должно быть не меньше 1'}"
            )
        if point.next_node_id is not None and point.next_node_id not in points:
            errors.append(
                f"пункт «{point.name}» должен передавать сообщения только "
                "в другой пункт обработки"
            )

    for sensor in snapshot.sensors:
        distribution_error = _time_distribution_error(
            sensor.distribution_id,
            sensor.intensity,
            sensor.variance,
        )
        if distribution_error:
            errors.append(
                f"у датчика «{sensor.name}» {distribution_error}"
            )
        selection_error = _selection_distribution_error(
            sensor.selection_distribution_id,
            sensor.selection_mean,
            sensor.selection_variance,
        )
        if selection_error:
            errors.append(
                f"у датчика «{sensor.name}» неверны параметры "
                f"селективности: {selection_error}"
            )
        if not sensor.available_group_ids:
            errors.append(
                f"у датчика «{sensor.name}» не задан список доступных групп"
            )
        elif len(sensor.available_group_ids) != len(
            set(sensor.available_group_ids)
        ):
            errors.append(
                f"у датчика «{sensor.name}» список доступных групп "
                "содержит повторы"
            )
        else:
            missing_group_ids = [
                group_id
                for group_id in sensor.available_group_ids
                if group_id not in group_ids
            ]
            if missing_group_ids:
                errors.append(
                    f"у датчика «{sensor.name}» указаны неизвестные группы: "
                    f"{', '.join(map(str, missing_group_ids))}"
                )
        if sensor.next_node_id not in points:
            errors.append(
                f"датчик «{sensor.name}» должен передавать сообщения "
                "в пункт обработки"
            )

    incoming_to_sensors = _incoming_sensor_links(snapshot)
    for sensor_name, source_names in incoming_to_sensors.items():
        errors.append(
            f"датчик «{sensor_name}» не может иметь входящие связи "
            f"(источники: {', '.join(source_names)})"
        )

    path_sources = [
        (f"датчика «{sensor.name}»", sensor.next_node_id)
        for sensor in snapshot.sensors
        if sensor.next_node_id in points
    ]
    path_sources.extend(
        (f"пункта «{point.name}»", point.point_id)
        for point in snapshot.points
    )
    for source_name, first_point_id in path_sources:
        path_error = _validate_path_to_central(
            source_name,
            first_point_id,
            points,
            central_point_id,
        )
        if path_error is not None:
            errors.append(path_error)

    if errors:
        unique_errors = list(dict.fromkeys(errors))
        details = "\n".join(f"• {error}" for error in unique_errors)
        raise ConfigurationError(
            "Структура информационной системы не соответствует требованиям:\n"
            f"{details}"
        )


def _incoming_sensor_links(
    snapshot: ConfigurationSnapshot,
) -> dict[str, list[str]]:
    sensors = {sensor.sensor_id: sensor for sensor in snapshot.sensors}
    incoming: dict[str, list[str]] = {}
    sources = [
        *((sensor.name, sensor.next_node_id) for sensor in snapshot.sensors),
        *((point.name, point.next_node_id) for point in snapshot.points),
    ]
    for source_name, target_id in sources:
        target = sensors.get(target_id)
        if target is not None:
            incoming.setdefault(target.name, []).append(source_name)
    return incoming


def _validate_selection_distribution(
    distribution_id: int,
    mean: float,
    variance: float,
    field_name: str,
) -> None:
    error = _selection_distribution_error(
        distribution_id,
        mean,
        variance,
    )
    if error:
        raise ConfigurationError(f"{field_name}: {error}")


def _selection_distribution_error(
    distribution_id: int,
    mean: float,
    variance: float,
) -> str | None:
    if distribution_id not in {1, 2, 3, 4}:
        return f"неподдерживаемое распределение {distribution_id}"
    if variance < 0:
        return "дисперсия не может быть отрицательной"
    if distribution_id == 3 and mean <= 0:
        return (
            "математическое ожидание экспоненциального "
            "распределения должно быть больше нуля"
        )
    return None


def _validate_time_distribution(
    distribution_id: int,
    expected_value: float,
    variance: float,
    field_name: str,
) -> None:
    error = _time_distribution_error(
        distribution_id,
        expected_value,
        variance,
    )
    if error:
        raise ConfigurationError(f"{field_name}: {error}")


def _time_distribution_error(
    distribution_id: int,
    expected_value: float,
    variance: float,
) -> str | None:
    if distribution_id not in {1, 2, 3, 4}:
        return f"используют неподдерживаемое распределение {distribution_id}"
    if expected_value <= 0:
        return "математическое ожидание времени должно быть больше нуля"
    if variance < 0:
        return "дисперсия времени не может быть отрицательной"
    if (
        distribution_id == 2
        and expected_value - sqrt(3 * variance) <= 0
    ):
        return (
            "параметры равномерного распределения допускают "
            "неположительное время"
        )
    return None


def _validate_path_to_central(
    source_name: str,
    first_point_id: int | None,
    points: dict[int, ProcessingPointRecord],
    central_point_id: int | None,
) -> str | None:
    visited: set[int] = set()
    current_id: int | None = first_point_id
    while current_id is not None:
        if current_id in visited:
            return f"в маршруте от {source_name} обнаружен цикл"
        visited.add(current_id)
        point = points.get(current_id)
        if point is None:
            return f"маршрут от {source_name} содержит неизвестный узел"
        if current_id == central_point_id:
            return None
        current_id = point.next_node_id

    if central_point_id is not None:
        return f"маршрут от {source_name} не достигает центрального пункта"
    return None
