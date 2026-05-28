from typing import List

from simulation.events.base_event import Event
from simulation.interfaces import EventWriter


class SimulationHistory:
    def __init__(self, writer: EventWriter, batch_size: int = 50_000):
        self.writer = writer
        self.batch_size = batch_size
        self.event_log: List[tuple] = []

    def add_message(self, event: Event) -> None:
        self.event_log.append(event.to_tuple())
        if len(self.event_log) >= self.batch_size:
            self.flush()

    def flush(self) -> None:
        if self.event_log:
            self.writer.write(self.event_log)
            self.event_log = []
