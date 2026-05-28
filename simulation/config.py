from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List

from domain.processing_point import ProcessingPoint
from domain.sensor import Sensor
from domain.group import Group


@dataclass(frozen=True)
class SimulationConfig:
    start: datetime
    end: datetime
    sensors: Dict[int, Sensor]
    points: Dict[int, ProcessingPoint]
    paths: Dict[int, List[int]]
    groups: Dict[int, Group]
    process_expired_data: bool = True

    def __post_init__(self):
        if self.start >= self.end:
            raise ValueError(f"start must be before end: {self.start} >= {self.end}")
