from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from db.models import (
    Distribution as DistributionModel,
    GroupObject,
    Node,
    Path,
    ProcessingPoint as ProcessingPointModel,
    Sensor as SensorModel,
)
from settings import get_database_url
from utils.distributions import (
    DeterministicDistribution,
    Distribution,
    ExponentialDistribution,
    NormalDistribution,
    UniformDistribution,
)

if TYPE_CHECKING:
    from simulation.config import SimulationConfig


_DISTRIBUTION_NAMES: dict[type, str] = {
    DeterministicDistribution: "deterministic",
    UniformDistribution:       "uniform",
    ExponentialDistribution:   "exponential",
    NormalDistribution:        "normal",
}


def _dist_params(dist: Distribution) -> tuple[float, float]:
    if isinstance(dist, DeterministicDistribution):
        return dist.value, 0.0
    if isinstance(dist, UniformDistribution):
        return dist.expected_value, dist.variance
    if isinstance(dist, ExponentialDistribution):
        return dist.mean, 0.0
    if isinstance(dist, NormalDistribution):
        return dist.expected_value, dist.variance
    raise TypeError(f"Unknown distribution type: {type(dist)}")


class ConfigWriter:
    def __init__(self, session: Session):
        self._session = session
        self._dist_cache: dict[str, int] = {}


    def write(self, config: SimulationConfig) -> None:
        self._load_distribution_ids()
        self._write_nodes(config)
        self._write_sensors(config)
        self._write_processing_points(config)
        self._write_paths(config)
        self._write_groups(config)
        self._session.flush()

    def _load_distribution_ids(self) -> None:
        rows = self._session.execute(select(DistributionModel)).scalars().all()
        self._dist_cache = {d.distribution_name: d.distribution_id for d in rows}

    def _get_dist_id(self, dist: Distribution) -> int:
        name = _DISTRIBUTION_NAMES[type(dist)]
        dist_id = self._dist_cache.get(name)
        if dist_id is None:
            raise ValueError(
                f"Distribution '{name}' not found in DB. "
                "Run dml.sql to seed the distributions table."
            )
        return dist_id

    def _write_nodes(self, config: SimulationConfig) -> None:
        existing_ids: set[int] = {
            row[0]
            for row in self._session.execute(select(Node.node_id))
        }

        new_nodes: list[Node] = []
        for sensor_id in config.sensors:
            if sensor_id not in existing_ids:
                new_nodes.append(Node(node_id=sensor_id, node_type="sensor"))
        for point_id in config.points:
            if point_id not in existing_ids:
                new_nodes.append(Node(node_id=point_id, node_type="processing_point"))

        self._session.add_all(new_nodes)
        self._session.flush()

    def _write_sensors(self, config: SimulationConfig) -> None:
        existing_ids: set[int] = {
            row[0]
            for row in self._session.execute(select(SensorModel.sensor_id))
        }

        new_sensors: list[SensorModel] = []
        for sensor_id, sensor in config.sensors.items():
            if sensor_id in existing_ids:
                continue
            mean, variance = _dist_params(sensor.distribution)
            new_sensors.append(SensorModel(
                sensor_id=sensor_id,
                sensor_name=f"sensor_{sensor_id}",
                distribution_id=self._get_dist_id(sensor.distribution),
                intensity=mean,
                variance=variance,
            ))

        self._session.add_all(new_sensors)
        self._session.flush()

    def _write_processing_points(self, config: SimulationConfig) -> None:
        existing_ids: set[int] = {
            row[0]
            for row in self._session.execute(select(ProcessingPointModel.point_id))
        }

        new_points: list[ProcessingPointModel] = []
        for point_id, point in config.points.items():
            if point_id in existing_ids:
                continue
            mean, variance = _dist_params(point.distribution)
            new_points.append(ProcessingPointModel(
                point_id=point_id,
                point_name=f"point_{point_id}",
                distribution_id=self._get_dist_id(point.distribution),
                expected_value=mean,
                variance=variance,
                channels=point.channels,
            ))

        self._session.add_all(new_points)
        self._session.flush()

    def _write_paths(self, config: SimulationConfig) -> None:
        existing_pairs: set[tuple[int, int]] = {
            (row[0], row[1])
            for row in self._session.execute(select(Path.source_id, Path.target_id))
        }

        new_paths: list[Path] = []
        for source_id, targets in config.paths.items():
            for target_id in targets:
                if (source_id, target_id) not in existing_pairs:
                    new_paths.append(Path(source_id=source_id, target_id=target_id))

        self._session.add_all(new_paths)
        self._session.flush()

    def _write_groups(self, config: SimulationConfig) -> None:
        existing_ids: set[int] = {
            row[0]
            for row in self._session.execute(select(GroupObject.group_id))
        }

        new_groups: list[GroupObject] = []
        for group_id, group in config.groups.items():
            if group_id in existing_ids:
                continue
            mean, variance = _dist_params(group.distribution)
            new_groups.append(GroupObject(
                group_id=group_id,
                group_name=f"group_{group_id}",
                start_object_id=None,
                end_object_id=None,
                lifetime_info_distribution=self._get_dist_id(group.distribution),
                lifetime_info_mean=mean,
                lifetime_info_variance=variance,
            ))

        self._session.add_all(new_groups)
        self._session.flush()


def write_config(config: SimulationConfig) -> None:
    """Convenience function: create engine, write config, commit."""
    engine = create_engine(get_database_url())
    with Session(engine) as session:
        writer = ConfigWriter(session)
        writer.write(config)
        session.commit()
