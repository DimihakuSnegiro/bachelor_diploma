from typing import TYPE_CHECKING

from .base_event import Event
from model.enums import EventCode
from .event_factory import EventFactory
from utils.generate_time import generate_time

if TYPE_CHECKING:
    from core.simulation_engine import SimulationEngine

class StartProcessingEvent(Event):
    def _schedule_next_queued_task(self, simulation: 'SimulationEngine', processing_point):
        next_task = processing_point.release_channel()

        if not next_task:
            return

        next_task_info, next_source_id = next_task
        new_event = EventFactory.create_event(
            event_info=next_task_info,
            location_point_id=self.location_point_id,
            event_code=EventCode.START_PROCESSING,
            event_time=self.event_time,
            source_id=next_source_id,
            reserved_channel=True
        )
        simulation.add_event(new_event)

    def _is_expired(self, simulation: 'SimulationEngine') -> bool:
        return (
            not simulation.process_expired_data
            and self.event_info.relevance_time is not None
            and self.event_time > self.event_info.relevance_time
        )

    def make_event(self, simulation: 'SimulationEngine'):
        current_point = self.location_point_id
        
        processing_point = simulation.points[current_point]

        task_info = self.event_info

        if self._is_expired(simulation):
            self.event_code = EventCode.EXPIRED_DATA_DROPPED
            if self.reserved_channel:
                self._schedule_next_queued_task(simulation, processing_point)
            return

        if self.reserved_channel or processing_point.enter(task_info, self.source_id):
            processing_delay = generate_time(
                processing_point.distribution_id,
                processing_point.expected_value,
                processing_point.variance
            )
            end_time = self.event_time + processing_delay
            new_event = EventFactory.create_event(
                event_info = task_info,
                location_point_id = current_point,
                event_code = EventCode.END_PROCESSING,
                event_time = end_time,
                source_id = self.source_id
            )
            simulation.add_event(new_event)
        else:
            self.event_code = EventCode.WAITING_IN_QUEUE
