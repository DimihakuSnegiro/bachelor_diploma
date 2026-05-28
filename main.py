from datetime import datetime

from simulation.engine import SimulationEngine
from simulation.history import SimulationHistory
from simulation.config import SimulationConfig
from db.postgres_writer import PostgresEventWriter

from domain.processing_point import ProcessingPoint
from domain.group import Group
from domain.sensor import Sensor
from utils.distributions import DeterministicDistribution


start_time = datetime(2026, 5, 6, 16, 10, 0)
end_time = datetime(2026, 5, 6, 18, 10, 0)

groups = {
    1: Group(
        group_id=1,
        start_object_id=1,
        end_object_id=5,
        distribution=DeterministicDistribution(value=30.0),
    ),
    2: Group(
        group_id=2,
        start_object_id=6,
        end_object_id=10,
        distribution=DeterministicDistribution(value=45.0),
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
        distribution=DeterministicDistribution(value=5.0),
    )
}

points = {
    2: ProcessingPoint(
        processing_point_id=2,
        distribution=DeterministicDistribution(value=3.0),
        channels=1,
    ),
    3: ProcessingPoint(
        processing_point_id=3,
        distribution=DeterministicDistribution(value=4.0),
        channels=1,
    ),
    4: ProcessingPoint(
        processing_point_id=4,
        distribution=DeterministicDistribution(value=2.0),
        channels=1,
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
