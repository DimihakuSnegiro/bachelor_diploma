from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List
from model.processing_point import ProcessingPoint
from model.sensor import Sensor
from model.group import Group

@dataclass(frozen=True)
class SimulationConfig:
    start: datetime
    end: datetime
    sensors: Dict[int, Sensor]
    points: Dict[int, ProcessingPoint]
    paths: Dict[int, List[int]]
    groups: Dict[int, Group]
    process_expired_data: bool = True
