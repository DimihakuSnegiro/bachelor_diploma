from datetime import datetime

from core.simulation_engine import SimulationEngine
from core.event_log import SimulationHistory
from core.simulation_settings import SimulationConfig
from db.postgres_writer import PostgresEventWriter

from model.processing_point import ProcessingPoint
from model.group import Group
from model.sensor import Sensor


start_time = datetime(2026, 5, 6, 16, 10, 0)
end_time = datetime(2026, 5, 6, 18, 10, 0)

groups = {
    1: Group(
        group_id=1,
        start_object_id=1,
        end_object_id=5,
        distribution_id=1,
        expected_lifetime=30.0,
        variance_lifetime=5.0
    ),
    2: Group(
        group_id=2,
        start_object_id=6,
        end_object_id=10,
        distribution_id=1,
        expected_lifetime=45.0,
        variance_lifetime=10.0
    )
}

paths = {
    1: [2],
    2: [3, 4],
    3: [],
    4: []
}

sensors = {
    1: Sensor(
        sensor_id=1,
        start_detection=start_time,
        distribution_id=1,
        expected_value=5.0,
        variance=1.0
    )
}

points = {
    2: ProcessingPoint(
        processing_point_id=2,
        distribution_id=1,
        expected_value=3.0,
        variance=1.0,
        channels=1
    ),
    3: ProcessingPoint(
        processing_point_id=3,
        distribution_id=1,
        expected_value=4.0,
        variance=1.0,
        channels=1
    ),
    4: ProcessingPoint(
        processing_point_id=4,
        distribution_id=1,
        expected_value=2.0,
        variance=1.0,
        channels=1
    )
}

simulation_config = SimulationConfig(
    start=start_time,
    end=end_time,
    sensors=sensors,
    points=points,
    paths=paths,
    groups=groups,
    process_expired_data=True
)

with PostgresEventWriter() as writer:
    history = SimulationHistory(writer=writer)
    engine = SimulationEngine(settings=simulation_config, event_history=history)
    engine.run_simulation()
