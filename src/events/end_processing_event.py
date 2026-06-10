from .base_event import Event
from domain.enums import EventCode
from .event_factory import EventFactory
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from simulation.simulation import SimulationEngine

class EndProcessingEvent(Event):
    def make_event(self, simulation: 'SimulationEngine'):
        current_point = self.location_point_id
        state = simulation.points[current_point]
        next_task = state.finish()

        if next_task:
            next_task_info, next_source_id = next_task
            new_event = EventFactory.create_event(
                event_info=next_task_info,
                location_point_id=current_point,
                event_code=EventCode.START_PROCESSING,
                event_time=self.event_time,
                source_id=next_source_id,
                reserved_channel=True
            )
            simulation.add_event(new_event)

        if (
            not simulation.process_expired_data
            and self.event_info.relevance_time is not None
            and self.event_time > self.event_info.relevance_time
        ):
            self.event_code = EventCode.EXPIRED_DATA_DROPPED
            return

        next_point = simulation.next_point(current_point)
        if next_point is not None:
            new_event = EventFactory.create_event(
                event_info=self.event_info,
                location_point_id=next_point,
                event_code=EventCode.START_PROCESSING,
                event_time=self.event_time,
                source_id=current_point
            )
            simulation.add_event(new_event)
