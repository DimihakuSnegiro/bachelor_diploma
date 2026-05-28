from datetime import datetime
from typing import List
import heapq

from utils.generate_time import generate_time
from core.simulation_settings import SimulationConfig
from core.event_log import SimulationHistory
from events.base_event import Event
from model.enums import EventCode
from model.task import TaskInfo
from events.event_factory import EventFactory


class SimulationEngine:
    def __init__(self, settings: SimulationConfig, event_history: SimulationHistory):
        self.events_queue: List[Event] = []
        self.event_history = event_history
        self.start = settings.start
        self.end = settings.end
        self.sensors = settings.sensors
        self.points = settings.points
        self.paths = settings.paths
        self.groups = settings.groups
        self.process_expired_data = settings.process_expired_data

    def add_event(self, new_event: Event) -> None:
        heapq.heappush(self.events_queue, new_event)

    def get_expiration_time(self, current_time: datetime, group_id: int) -> datetime:
        group = self.groups[group_id]
        delay = generate_time(group.distribution_id, group.expected_lifetime, group.variance_lifetime)
        return current_time + delay

    def run_simulation(self) -> None:
        for sensor_id, sensor in self.sensors.items():
            dummy_info = TaskInfo(
                group_id=None,
                object_id=None,
                sensor_id=None,
                trigger_number=None,
                relevance_time=None
            )
            new_event = EventFactory.create_event(
                event_info=dummy_info,
                location_point_id=sensor_id,
                event_code=EventCode.DETECTION,
                event_time=sensor.start_detection
            )
            self.add_event(new_event)

        while self.events_queue:
            current_event = heapq.heappop(self.events_queue)
            if current_event.event_time > self.end:
                break
            current_event.make_event(self)
            self.event_history.add_message(current_event)

        self.event_history.flush()
