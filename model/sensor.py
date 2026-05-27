import random
from datetime import datetime
from typing import Dict
from typing import Optional, Tuple
from model.group import Group
from utils.generate_time import generate_time

class Sensor:
    def __init__(self, sensor_id: int, start_detection: datetime, distribution_id: int, expected_value: float, variance: float):
        self.sensor_id = sensor_id
        self.start_detection = start_detection
        self.last_detection = start_detection
        self.distribution_id = distribution_id
        self.expected_value = expected_value
        self.variance = variance
        self.trigger_count = 0

    def detect(self, groups: Dict[int, Group]) -> Tuple[Optional[int], Optional[int]]:
        if not groups:
            return None, None

        self.trigger_count += 1
        group = random.choice(list(groups.values()))
        object_id = random.randint(group.start_object_id, group.end_object_id)
        return group.group_id, object_id

    def get_trigger_count(self) -> int:
        return self.trigger_count

    def get_next_trigger(self):
        delay = generate_time(self.distribution_id, self.expected_value, self.variance)
        self.last_detection = self.last_detection + delay
        return self.last_detection
