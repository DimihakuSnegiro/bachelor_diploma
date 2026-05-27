from datetime import datetime
from utils.generate_time import generate_time
from .simulation_settings import SimulationConfig
from typing import List
from events.base_event import Event
from model.enums import EventCode
from model.object import Object
from model.task import TaskInfo
from events.event_factory import EventFactory
from db.add_events import add_events
import heapq

class SimulationHistory:
    def __init__(self, batch_size=50_000):
        self.batch_size = batch_size
        self.event_log: List[tuple] = []

    def add_message(self, event: Event):
        self.event_log.append(event.to_tuple())
        if len(self.event_log) >= self.batch_size:
            self.flush()

    def flush(self):
        if self.event_log:
            add_events(self.event_log)
            self.event_log = []

class SimulationEngine:
    def __init__(self, settings: SimulationConfig, event_history: SimulationHistory):
        self.events_queue: List[Event] = []
        self.objects: List[Object] = []
        self.event_history = event_history
        self.start = settings.start
        self.end = settings.end
        self.sensors = settings.sensors
        self.points = settings.points
        self.paths = settings.paths
        self.groups = settings.groups

    def add_event(self, new_event: Event):
        heapq.heappush(self.events_queue, new_event)

    def get_expiration_time(self, current_time: datetime, group_id: int) -> datetime:
        group = self.groups[group_id]
        delay = generate_time(group.distribution_id, group.expected_lifetime, group.variance_lifetime)
        return current_time + delay

    def run_simulation(self):
        for group_id, group in self.groups.items():
            for object_id in range(group.start_object_id, group.end_object_id + 1):
                self.objects.append(Object(
                    group_id=group_id,
                    object_id=object_id
                ))

        for sensor_id, sensor in self.sensors.items():
            dummy_info = TaskInfo(
                group_id=None,
                object_id=None,
                sensor_id=None,
                trigger_number=None,
                source_id=None,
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
