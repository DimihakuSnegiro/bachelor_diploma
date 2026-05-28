from .base_event import Event
from model.enums import EventCode
from model.task import TaskInfo
from .event_factory import EventFactory
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from core.simulation_engine import SimulationEngine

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

        next_points = simulation.paths.get(current_point, [])
        for point in next_points:
            task_info = TaskInfo(
                group_id=self.event_info.group_id,
                object_id=self.event_info.object_id,
                sensor_id=self.event_info.sensor_id,
                trigger_number=self.event_info.trigger_number,
                relevance_time=self.event_info.relevance_time
            )
            new_event = EventFactory.create_event(
                event_info=task_info,
                location_point_id=point,
                event_code=EventCode.START_PROCESSING,
                event_time=self.event_time,
                source_id=current_point
            )
            simulation.add_event(new_event)
