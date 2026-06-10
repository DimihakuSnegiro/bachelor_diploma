from abc import ABC, abstractmethod
from datetime import datetime
from domain.task import TaskInfo
from domain.enums import EventCode
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from simulation.simulation import SimulationEngine, SimulationHistory

class Event(ABC):
    event_count = 0

    def __init__(
        self,
        event_info: TaskInfo,
        location_point_id: int,
        event_code: EventCode,
        event_time: datetime,
        source_id: Optional[int] = None,
        reserved_channel: bool = False
    ):
        self.event_info = event_info
        self.location_point_id = location_point_id
        self.event_code = event_code
        self.event_time = event_time
        self.source_id = source_id
        self.reserved_channel = reserved_channel
        Event.event_count += 1
        self.order = Event.event_count

    def __eq__(self, other):
        return self.event_time == other.event_time and self.order == other.order

    def __lt__(self, other):
        if self.event_time != other.event_time:
            return self.event_time < other.event_time
        return self.order < other.order

    def get_location(self):
        return self.location_point_id

    def record(self, simulation: 'SimulationEngine', history: 'SimulationHistory'):
        info = self.event_info
        history.record_event({
            "group_id": info.group_id,
            "object_id": info.object_id,
            "sensor_id": info.sensor_id,
            "trigger_number": info.trigger_number,
            "node_id": self.location_point_id,
            "action_id": self.event_code.value,
            "action_time": self.event_time,
        })

    @abstractmethod
    def make_event(self, simulation: 'SimulationEngine'):
        pass
