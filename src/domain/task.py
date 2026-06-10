from dataclasses import dataclass
from datetime import datetime

@dataclass
class TaskInfo:
    group_id: int
    object_id: int
    sensor_id: int
    trigger_number: int
    detection_time: datetime
    relevance_time: datetime
