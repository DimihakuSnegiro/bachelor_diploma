from datetime import datetime
from typing import Dict, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from simulation.simulation_settings import SimulationConfig
from db import models as orm
from db.database import SessionLocal
from domain.group import Group
from domain.processing_point import ProcessingPoint
from domain.sensor import Sensor


def load_simulation_config(
    start: datetime,
    end: datetime,
    process_expired_data: bool = True,
) -> SimulationConfig:
    with SessionLocal() as session:
        return SimulationConfig(
            start=start,
            end=end,
            sensors=load_sensors(session, start),
            points=load_points(session),
            groups=load_groups(session),
            next_node=load_topology(session),
            process_expired_data=process_expired_data,
        )


def load_sensors(session: Session, start: datetime) -> Dict[int, Sensor]:
    rows = session.execute(select(orm.Sensor)).scalars().all()
    group_choices = session.execute(
        select(orm.SensorGroupChoice).order_by(
            orm.SensorGroupChoice.sensor_id,
            orm.SensorGroupChoice.group_position,
        )
    ).scalars().all()
    group_ids_by_sensor: dict[int, list[int]] = {}
    for choice in group_choices:
        group_ids_by_sensor.setdefault(choice.sensor_id, []).append(
            choice.group_id
        )

    return {
        row.sensor_id: Sensor(
            sensor_id=row.sensor_id,
            start_detection=start,
            distribution_id=row.distribution_id,
            expected_value=row.intensity,
            variance=row.variance,
            available_group_ids=group_ids_by_sensor.get(row.sensor_id, ()),
            selection_distribution_id=row.selection_distribution_id,
            selection_mean=row.selection_mean,
            selection_variance=row.selection_variance,
        )
        for row in rows
    }


def load_points(session: Session) -> Dict[int, ProcessingPoint]:
    rows = session.execute(select(orm.ProcessingPoint)).scalars().all()
    return {
        row.point_id: ProcessingPoint(
            processing_point_id=row.point_id,
            distribution_id=row.distribution_id,
            expected_value=row.expected_value,
            variance=row.variance,
            channels=row.channels,
        )
        for row in rows
    }


def load_groups(session: Session) -> Dict[int, Group]:
    rows = session.execute(select(orm.GroupObject)).scalars().all()
    return {
        row.group_id: Group(
            group_id=row.group_id,
            start_object_id=row.start_object_id,
            end_object_id=row.end_object_id,
            distribution_id=row.lifetime_info_distribution,
            expected_lifetime=row.lifetime_info_mean,
            variance_lifetime=row.lifetime_info_variance,
        )
        for row in rows
    }


def load_topology(session: Session) -> Dict[int, Optional[int]]:
    rows = session.execute(select(orm.Node)).scalars().all()
    return {row.node_id: row.next_node_id for row in rows}
