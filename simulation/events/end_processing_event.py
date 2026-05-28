from typing import TYPE_CHECKING

from .base_event import Event
from .event_factory import EventFactory
from domain.enums import EventCode

if TYPE_CHECKING:
    from simulation.engine import SimulationEngine


class EndProcessingEvent(Event):
    def make_event(self, simulation: 'SimulationEngine'):
        current_point = self.location_point_id
        next_task = simulation.points[current_point].finish()

        if next_task:
            next_task_info, next_source_id = next_task
            simulation.add_event(EventFactory.create_event(
                event_info=next_task_info,
                location_point_id=current_point,
                event_code=EventCode.START_PROCESSING,
                event_time=self.event_time,
                source_id=next_source_id,
                reserved_channel=True
            ))

        for point in simulation.paths.get(current_point, []):
            simulation.add_event(EventFactory.create_event(
                event_info=self.event_info,
                location_point_id=point,
                event_code=EventCode.START_PROCESSING,
                event_time=self.event_time,
                source_id=current_point
            ))
