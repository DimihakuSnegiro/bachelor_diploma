from .base_event import Event
from domain.enums import EventCode
from domain.task import TaskInfo
from .event_factory import EventFactory
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from simulation.simulation import SimulationEngine, SimulationHistory

class DetectionEvent(Event):
    def make_event(self, simulation: 'SimulationEngine'):
        sensor_id = self.location_point_id
        sensor = simulation.sensors[sensor_id]

        group_id, object_id = sensor.detect(simulation.groups)

        if group_id is None or object_id is None:
            return

        trigger_number = sensor.get_trigger_count()

        relevance_time = simulation.get_expiration_time(self.event_time, group_id)

        task_info = TaskInfo(
            group_id=group_id,
            object_id=object_id,
            sensor_id=sensor_id,
            trigger_number=trigger_number,
            detection_time=self.event_time,
            relevance_time=relevance_time
        )
        self.event_info = task_info

        first_point = simulation.next_point(sensor_id)
        if first_point is not None:
            simulation.add_event(EventFactory.create_event(
                event_info=task_info,
                location_point_id=first_point,
                event_code=EventCode.START_PROCESSING,
                event_time=self.event_time,
                source_id=sensor_id
            ))

        next_trigger_time = sensor.get_next_trigger()
        dummy_info = TaskInfo(
            group_id=None,
            object_id=None,
            sensor_id=None,
            trigger_number=None,
            detection_time=None,
            relevance_time=None
        )
        simulation.add_event(EventFactory.create_event(
            event_info=dummy_info,
            location_point_id=sensor_id,
            event_code=EventCode.DETECTION,
            event_time=next_trigger_time
        ))

    def record(self, simulation: 'SimulationEngine', history: 'SimulationHistory'):
        info = self.event_info
        if info.group_id is None:
            return

        history.record_message({
            "group_id": info.group_id,
            "object_id": info.object_id,
            "sensor_id": info.sensor_id,
            "trigger_number": info.trigger_number,
            "detection_time": info.detection_time,
            "relevance_time": info.relevance_time,
        })

        history.record_event({
            "group_id": info.group_id,
            "object_id": info.object_id,
            "sensor_id": info.sensor_id,
            "trigger_number": info.trigger_number,
            "node_id": info.sensor_id,
            "action_id": EventCode.DETECTION.value,
            "action_time": info.detection_time,
        })
