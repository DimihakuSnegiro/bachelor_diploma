from .base_event import Event
from core.simulation import SimulationEngine
from model.enums import EventCode
from .event_factory import EventFactory
from utils.generate_time import generate_time

class StartProcessingEvent(Event):
    def make_event(self, simulation: SimulationEngine):
        current_point = self.location_point_id
        
        processing_point = simulation.points[current_point]

        task_info = self.event_info

        if processing_point.enter(task_info, self.source_id):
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
