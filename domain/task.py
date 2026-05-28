from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass(frozen=True)
class TaskInfo:
    group_id: Optional[int]
    object_id: Optional[int]
    sensor_id: Optional[int]
    trigger_number: Optional[int]
    relevance_time: Optional[datetime]
    detection_time: Optional[datetime] = None
