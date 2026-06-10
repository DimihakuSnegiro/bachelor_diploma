from datetime import datetime
from utils.generate_time import generate_time
from .simulation_settings import SimulationConfig
from typing import List, Optional
from events.base_event import Event
from domain.enums import EventCode
from domain.task import TaskInfo
from events.event_factory import EventFactory
from db.dynamics import write_dynamics
import heapq

class SimulationHistory:
    def __init__(self, batch_size=50_000):
        self.batch_size = batch_size
        self.messages: List[dict] = []
        self.events: List[dict] = []

    def record_message(self, message: dict):
        self.messages.append(message)
        self.maybe_flush()

    def record_event(self, event: dict):
        self.events.append(event)
        self.maybe_flush()

    def maybe_flush(self):
        if len(self.messages) + len(self.events) >= self.batch_size:
            self.flush()

    def flush(self):
        if self.messages or self.events:
            write_dynamics(self.messages, self.events)
            self.messages = []
            self.events = []

class SimulationEngine:
    def __init__(self, settings: SimulationConfig, event_history: SimulationHistory):
        self.events_queue: List[Event] = []
        self.event_history = event_history
        self.start = settings.start
        self.end = settings.end
        self.sensors = settings.sensors
        self.points = settings.points
        self.groups = settings.groups
        self.next_node = settings.next_node
        self.process_expired_data = settings.process_expired_data

    def add_event(self, new_event: Event):
        heapq.heappush(self.events_queue, new_event)

    def next_point(self, node_id: int) -> Optional[int]:
        return self.next_node.get(node_id)

    def get_expiration_time(self, current_time: datetime, group_id: int) -> datetime:
        group = self.groups[group_id]
        delay = generate_time(group.distribution_id, group.expected_lifetime, group.variance_lifetime)
        return current_time + delay

    def run_simulation(self):
        Event.event_count = 0
        for sensor_id, sensor in self.sensors.items():
            dummy_info = TaskInfo(
                group_id=None,
                object_id=None,
                sensor_id=None,
                trigger_number=None,
                detection_time=None,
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
            current_event.record(self, self.event_history)

        self.event_history.flush()
