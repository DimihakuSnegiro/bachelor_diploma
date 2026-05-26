from dataclasses import dataclass
from domain.entities.group import Group
from simulation.components.sensor import Sensor
from simulation.components.processing_point import ProcessingPoint

@dataclass
class SimulationContext:
    sensors: dict[int, Sensor]
    processing_points: dict[int, ProcessingPoint]
    groups: dict[int, Group]
    paths: dict[int, list[int]]