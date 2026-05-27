from .base_event import Event
from model.enums import EventCode
from model.task import TaskInfo
from .event_factory import EventFactory
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from core.simulation import SimulationEngine

class DetectionEvent(Event):
    def make_event(self, simulation: 'SimulationEngine'):
        sensor_id = self.location_point_id
        sensor = simulation.sensors[sensor_id]

        detected_object, trigger_number = sensor.detect(simulation.objects)

        if detected_object is None:
            return

        relevance_time = simulation.get_expiration_time(self.event_time, detected_object.group_id)

        task_info = TaskInfo(
            group_id=detected_object.group_id,
            object_id=detected_object.object_id,
            sensor_id=sensor_id,
            trigger_number=trigger_number,
            source_id=None,
            relevance_time=relevance_time
        )
        self.event_info = task_info

        next_points = simulation.paths.get(sensor_id, [])
        for point in next_points:
            new_event = EventFactory.create_event(
                event_info=task_info,
                location_point_id=point,
                event_code=EventCode.START_PROCESSING,
                event_time=self.event_time
            )
            simulation.add_event(new_event)

        next_trigger_time = sensor.get_next_trigger()
        dummy_info = TaskInfo(
            group_id=None,
            object_id=None,
            sensor_id=None,
            trigger_number=None,
            source_id=None,
            relevance_time=None
        )
        simulation.add_event(EventFactory.create_event(
            event_info=dummy_info,
            location_point_id=sensor_id,
            event_code=EventCode.DETECTION,
            event_time=next_trigger_time
        ))
