import numpy as np
from datetime import datetime, timedelta
from collections import deque
from domain.entities.info import ObjectInfo
from typing import Optional

class ProcessingPoint:
    def __init__(self, distribution_id: int, expected_value: float, variance: float, channels: int):
        self.distribution_id = distribution_id
        self.expected_value = expected_value
        self.variance = variance
        self.channels = channels
        self.busy_channels = 0
        self.queue = deque()
        self.currently_processing = 0

    def has_free_channel(self) -> bool:
        return self.busy_channels < self.channels
    
    def get_channels_count(self) -> int:
        return self.channels
    
    def enter(self, info: ObjectInfo) -> bool:
        if self.has_free_channel():
            self.busy_channels += 1
            return True
        self.queue.append(info)
        return False
    
    def finish(self) -> Optional[ObjectInfo]:
        self.busy_channels -= 1
        if self.queue:
            next_task = self.queue.popleft()
            self.busy_channels += 1
            return next_task
        return None