from datetime import datetime
from domain.task import TaskInfo
from domain.enums import EventCode
from .base_event import Event
from typing import Optional

class EventFactory:
    @staticmethod
    def create_event(
        event_info: TaskInfo, 
        location_point_id: int,
        event_code: EventCode,
        event_time: datetime,
        source_id: Optional[int] = None,
        reserved_channel: bool = False
    ) -> Event:
        if event_code == EventCode.START_PROCESSING:
            from .start_processing_event import StartProcessingEvent
            return StartProcessingEvent(event_info, location_point_id, event_code, event_time, source_id, reserved_channel)
        
        elif event_code == EventCode.END_PROCESSING:
            from .end_processing_event import EndProcessingEvent
            return EndProcessingEvent(event_info, location_point_id, event_code, event_time, source_id, reserved_channel)
        
        elif event_code == EventCode.DETECTION:
            from .detection_event import DetectionEvent
            return DetectionEvent(event_info, location_point_id, event_code, event_time, source_id, reserved_channel)

        raise ValueError(f"Unknown event code: {event_code}")
