from datetime import datetime
from typing import Optional
from dataclasses import dataclass

@dataclass
class ObjectInfo:
    group_id: int
    object_id: int
    detector_id: int
    detector_triggered_count: int
    detection_time: datetime
    relevance_time: datetime