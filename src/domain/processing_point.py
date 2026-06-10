from collections import deque
from typing import Deque, Optional, Tuple
from .task import TaskInfo

class ProcessingPoint:
    def __init__(self, processing_point_id: int, distribution_id: int, expected_value: float, variance: float, channels: int):
        self.processing_point_id = processing_point_id
        self.distribution_id = distribution_id
        self.expected_value = expected_value
        self.variance= variance
        self.channels = channels
        self.busy_channels = 0
        self.queue: Deque[Tuple[TaskInfo, Optional[int]]] = deque()

    def has_free_channel(self) -> bool:
        return self.busy_channels < self.channels
    
    def get_queue_size(self) -> int:
        return len(self.queue)
    
    def get_channels(self) -> int:
        return self.channels

    def enter(self, task: TaskInfo, source_id: Optional[int]) -> bool:
        if self.has_free_channel():
            self.busy_channels += 1
            return True
        
        self.queue.append((task, source_id))
        return False
    
    def release_channel(self) -> Optional[Tuple[TaskInfo, Optional[int]]]:
        if self.queue:
            return self.queue.popleft()

        self.busy_channels -= 1
        
        return None

    def finish(self) -> Optional[Tuple[TaskInfo, Optional[int]]]:
        return self.release_channel()
