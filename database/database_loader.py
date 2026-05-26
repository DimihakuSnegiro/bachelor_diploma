from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import select
from database.models import GroupObject, Sensor as ORMSensor, ProcessingPoint as ORMProcessingPoint, Path
from domain.entities.group import Group
from simulation.components.sensor import Sensor as DomainSensor
from simulation.components.processing_point import ProcessingPoint as DomainProcessingPoint
from simulation.simulation_context import SimulationContext

def load_simulation_context(session: Session, start_time: datetime) -> SimulationContext:
    group_models = session.scalars(select(GroupObject)).all()
    groups: dict[int, Group] = {
        g.group_id: Group(
            group_id=g.group_id,
            start_object_id=g.start_object_id,
            end_object_id=g.end_object_id,
            lifetime_info_distribution=g.lifetime_info_distribution,
            lifetime_info_mean=g.lifetime_info_mean,
            lifetime_info_variance=g.lifetime_info_variance
        )
        for g in group_models
    }

    sensor_models = session.scalars(select(ORMSensor)).all()
    sensors: dict[int, DomainSensor] = {
        s.sensor_id: DomainSensor(
            sensor_id=s.sensor_id,
            distribution_id=s.distribution_id,
            intensity=s.intensity,
            variance=s.variance,
            start_triggering=start_time
        )
        for s in sensor_models
    }

    point_models = session.scalars(select(ORMProcessingPoint)).all()
    processing_points: dict[int, DomainProcessingPoint] = {}
    
    for p in point_models:
        pt = DomainProcessingPoint(
            distribution_id=p.distribution_id,
            expected_value=p.expected_value,
            variance=p.variance,
            channels=p.channels
        )
        pt.point_id = p.point_id 
        processing_points[p.point_id] = pt

    path_models = session.scalars(select(Path)).all()
    paths: dict[int, list[int]] = {}
    
    for path in path_models:
        if path.source_id not in paths:
            paths[path.source_id] = []
        paths[path.source_id].append(path.target_id)

    return SimulationContext(
        sensors=sensors,
        processing_points=processing_points,
        groups=groups,
        paths=paths
    )