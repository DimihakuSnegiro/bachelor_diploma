from dataclasses import dataclass
from datetime import datetime
from typing import Dict, Optional
from domain.processing_point import ProcessingPoint
from domain.sensor import Sensor
from domain.group import Group

@dataclass
class SimulationConfig:
    start: datetime
    end: datetime
    sensors: Dict[int, Sensor]
    points: Dict[int, ProcessingPoint]
    groups: Dict[int, Group]
    next_node: Dict[int, Optional[int]]
    process_expired_data: bool = True
