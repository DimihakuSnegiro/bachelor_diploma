import random
from datetime import datetime
from typing import Dict, Optional, Tuple

from domain.group import Group
from utils.distributions import Distribution


class Sensor:
    def __init__(self, sensor_id: int, start_detection: datetime, distribution: Distribution):
        self.sensor_id = sensor_id
        self.start_detection = start_detection
        self.last_detection = start_detection
        self.distribution = distribution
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
        self.last_detection = self.last_detection + self.distribution.sample()
        return self.last_detection
