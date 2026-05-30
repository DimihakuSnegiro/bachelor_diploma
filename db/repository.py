from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import create_engine, select, delete, update
from sqlalchemy.orm import Session

from db.models import (
    ActionCode,
    Distribution,
    GroupObject,
    Node,
    Path,
    ProcessingPoint as ProcessingPointModel,
    Sensor as SensorModel,
)
from domain.group import Group
from domain.processing_point import ProcessingPoint
from domain.sensor import Sensor
from simulation.config import SimulationConfig
from settings import get_database_url
from utils.distributions import (
    DeterministicDistribution,
    ExponentialDistribution,
    NormalDistribution,
    UniformDistribution,
    Distribution as DistributionBase,
)


def _build_distribution(name: str, mean: float, variance: float) -> DistributionBase:
    if name == "deterministic":
        return DeterministicDistribution(value=mean)
    if name == "uniform":
        return UniformDistribution(expected_value=mean, variance=variance)
    if name == "exponential":
        return ExponentialDistribution(mean=mean)
    if name == "normal":
        return NormalDistribution(expected_value=mean, variance=variance)
    raise ValueError(f"Unknown distribution name: '{name}'")


def get_all_distributions(session: Session) -> list[Distribution]:
    return session.execute(select(Distribution)).scalars().all()


def add_distribution(session: Session, distribution_name: str) -> Distribution:
    distribution = Distribution(distribution_name=distribution_name)
    session.add(distribution)
    session.flush()
    return distribution


def get_distribution_by_name(session: Session, name: str) -> Optional[Distribution]:
    return session.execute(
        select(Distribution).where(Distribution.distribution_name == name)
    ).scalar_one_or_none()


def delete_distribution(session: Session, distribution_id: int) -> None:
    session.execute(
        delete(Distribution).where(Distribution.distribution_id == distribution_id)
    )


def get_all_action_codes(session: Session) -> list[ActionCode]:
    return session.execute(select(ActionCode)).scalars().all()


def add_action_code(
    session: Session,
    action_name: str,
    action_id: Optional[int] = None,
) -> ActionCode:
    action_code = ActionCode(action_id=action_id, action_name=action_name)
    session.add(action_code)
    session.flush()
    return action_code


def delete_action_code(session: Session, action_id: int) -> None:
    session.execute(delete(ActionCode).where(ActionCode.action_id == action_id))


def get_all_nodes(session: Session) -> list[Node]:
    return session.execute(select(Node)).scalars().all()


def add_node(session: Session, node_type: str, node_id: Optional[int] = None) -> Node:
    node = Node(node_id=node_id, node_type=node_type)
    session.add(node)
    session.flush()
    return node


def get_node_by_id(session: Session, node_id: int) -> Optional[Node]:
    return session.get(Node, node_id)


def delete_node(session: Session, node_id: int) -> None:
    session.execute(delete(Node).where(Node.node_id == node_id))


def add_sensor(
    session: Session,
    sensor_name: str,
    distribution_id: int,
    intensity: float,
    variance: float,
    sensor_id: Optional[int] = None,
) -> SensorModel:
    node = add_node(session, node_type="sensor", node_id=sensor_id)
    sensor = SensorModel(
        sensor_id=node.node_id,
        sensor_name=sensor_name,
        distribution_id=distribution_id,
        intensity=intensity,
        variance=variance,
    )
    session.add(sensor)
    session.flush()
    return sensor


def get_all_sensors(session: Session) -> list[SensorModel]:
    return session.execute(select(SensorModel)).scalars().all()


def get_sensor_by_id(session: Session, sensor_id: int) -> Optional[SensorModel]:
    return session.get(SensorModel, sensor_id)


def update_sensor(
    session: Session,
    sensor_id: int,
    *,
    sensor_name: Optional[str] = None,
    distribution_id: Optional[int] = None,
    intensity: Optional[float] = None,
    variance: Optional[float] = None,
) -> None:
    values = {k: v for k, v in dict(
        sensor_name=sensor_name,
        distribution_id=distribution_id,
        intensity=intensity,
        variance=variance,
    ).items() if v is not None}
    if values:
        session.execute(update(SensorModel).where(SensorModel.sensor_id == sensor_id).values(**values))


def delete_sensor(session: Session, sensor_id: int) -> None:
    session.execute(
        delete(Path).where((Path.source_id == sensor_id) | (Path.target_id == sensor_id))
    )
    session.execute(delete(SensorModel).where(SensorModel.sensor_id == sensor_id))
    session.execute(delete(Node).where(Node.node_id == sensor_id))


def add_processing_point(
    session: Session,
    point_name: str,
    distribution_id: int,
    expected_value: float,
    variance: float,
    channels: int,
    point_id: Optional[int] = None,
) -> ProcessingPointModel:
    node = add_node(session, node_type="processing_point", node_id=point_id)
    point = ProcessingPointModel(
        point_id=node.node_id,
        point_name=point_name,
        distribution_id=distribution_id,
        expected_value=expected_value,
        variance=variance,
        channels=channels,
    )
    session.add(point)
    session.flush()
    return point


def get_all_processing_points(session: Session) -> list[ProcessingPointModel]:
    return session.execute(select(ProcessingPointModel)).scalars().all()


def get_processing_point_by_id(session: Session, point_id: int) -> Optional[ProcessingPointModel]:
    return session.get(ProcessingPointModel, point_id)


def update_processing_point(
    session: Session,
    point_id: int,
    *,
    point_name: Optional[str] = None,
    distribution_id: Optional[int] = None,
    expected_value: Optional[float] = None,
    variance: Optional[float] = None,
    channels: Optional[int] = None,
) -> None:
    values = {k: v for k, v in dict(
        point_name=point_name,
        distribution_id=distribution_id,
        expected_value=expected_value,
        variance=variance,
        channels=channels,
    ).items() if v is not None}
    if values:
        session.execute(update(ProcessingPointModel).where(ProcessingPointModel.point_id == point_id).values(**values))


def delete_processing_point(session: Session, point_id: int) -> None:
    session.execute(
        delete(Path).where((Path.source_id == point_id) | (Path.target_id == point_id))
    )
    session.execute(delete(ProcessingPointModel).where(ProcessingPointModel.point_id == point_id))
    session.execute(delete(Node).where(Node.node_id == point_id))


def add_path(session: Session, source_id: int, target_id: int) -> Path:
    path = Path(source_id=source_id, target_id=target_id)
    session.add(path)
    session.flush()
    return path


def get_all_paths(session: Session) -> list[Path]:
    return session.execute(select(Path)).scalars().all()


def get_paths_from(session: Session, source_id: int) -> list[Path]:
    return session.execute(
        select(Path).where(Path.source_id == source_id)
    ).scalars().all()


def update_paths(session: Session, source_id: int, new_targets: list[int]) -> None:
    session.execute(delete(Path).where(Path.source_id == source_id))
    session.flush()
    session.add_all([Path(source_id=source_id, target_id=t) for t in new_targets])


def delete_paths_from(session: Session, source_id: int) -> None:
    session.execute(delete(Path).where(Path.source_id == source_id))


def delete_path(session: Session, path_id: int) -> None:
    session.execute(delete(Path).where(Path.path_id == path_id))


def add_group(
    session: Session,
    group_name: str,
    lifetime_info_distribution: int,
    lifetime_info_mean: float,
    lifetime_info_variance: float,
    start_object_id: Optional[int] = None,
    end_object_id: Optional[int] = None,
    group_id: Optional[int] = None,
) -> GroupObject:
    group = GroupObject(
        group_id=group_id,
        group_name=group_name,
        start_object_id=start_object_id,
        end_object_id=end_object_id,
        lifetime_info_distribution=lifetime_info_distribution,
        lifetime_info_mean=lifetime_info_mean,
        lifetime_info_variance=lifetime_info_variance,
    )
    session.add(group)
    session.flush()
    return group


def get_all_groups(session: Session) -> list[GroupObject]:
    return session.execute(select(GroupObject)).scalars().all()


def get_group_by_id(session: Session, group_id: int) -> Optional[GroupObject]:
    return session.get(GroupObject, group_id)


def update_group(
    session: Session,
    group_id: int,
    *,
    group_name: Optional[str] = None,
    lifetime_info_distribution: Optional[int] = None,
    lifetime_info_mean: Optional[float] = None,
    lifetime_info_variance: Optional[float] = None,
) -> None:
    values = {k: v for k, v in dict(
        group_name=group_name,
        lifetime_info_distribution=lifetime_info_distribution,
        lifetime_info_mean=lifetime_info_mean,
        lifetime_info_variance=lifetime_info_variance,
    ).items() if v is not None}
    if values:
        session.execute(update(GroupObject).where(GroupObject.group_id == group_id).values(**values))


def delete_group(session: Session, group_id: int) -> None:
    session.execute(delete(GroupObject).where(GroupObject.group_id == group_id))


def load_simulation_config(
    session: Session,
    start: datetime,
    end: datetime,
    process_expired_data: bool = True,
) -> SimulationConfig:
    dist_map: dict[int, Distribution] = {
        d.distribution_id: d
        for d in session.execute(select(Distribution)).scalars().all()
    }

    sensors: dict[int, Sensor] = {}
    for row in session.execute(select(SensorModel)).scalars().all():
        dist_row = dist_map[row.distribution_id]
        dist = _build_distribution(dist_row.distribution_name, row.intensity, row.variance)
        sensors[row.sensor_id] = Sensor(
            sensor_id=row.sensor_id,
            start_detection=start,
            distribution=dist,
        )

    points: dict[int, ProcessingPoint] = {}
    for row in session.execute(select(ProcessingPointModel)).scalars().all():
        dist_row = dist_map[row.distribution_id]
        dist = _build_distribution(dist_row.distribution_name, row.expected_value, row.variance)
        points[row.point_id] = ProcessingPoint(
            processing_point_id=row.point_id,
            distribution=dist,
            channels=row.channels,
        )

    all_node_ids = {n.node_id for n in session.execute(select(Node)).scalars().all()}
    paths: dict[int, list[int]] = {nid: [] for nid in all_node_ids}
    for row in session.execute(select(Path)).scalars().all():
        paths[row.source_id].append(row.target_id)

    groups: dict[int, Group] = {}
    for row in session.execute(select(GroupObject)).scalars().all():
        dist_row = dist_map[row.lifetime_info_distribution]
        dist = _build_distribution(
            dist_row.distribution_name,
            row.lifetime_info_mean,
            row.lifetime_info_variance,
        )
        groups[row.group_id] = Group(
            group_id=row.group_id,
            start_object_id=row.start_object_id or 1,
            end_object_id=row.end_object_id or 1,
            distribution=dist,
        )

    return SimulationConfig(
        start=start,
        end=end,
        sensors=sensors,
        points=points,
        paths=paths,
        groups=groups,
        process_expired_data=process_expired_data,
    )


def load_config(
    start: datetime,
    end: datetime,
    process_expired_data: bool = True,
) -> SimulationConfig:
    engine = create_engine(get_database_url())
    with Session(engine) as session:
        return load_simulation_config(session, start, end, process_expired_data)
