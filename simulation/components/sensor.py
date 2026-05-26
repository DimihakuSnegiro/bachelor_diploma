from datetime import datetime, timedelta
import numpy as np

from domain.entities.group import Group
from domain.entities.info import ObjectInfo
from utils.generate_time import generate_time


class Sensor:
    def __init__(self, sensor_id: int, distribution_id: int, intensity: float, variance: float, start_triggering: datetime):
        self.sensor_id = sensor_id
        self.distribution_id = distribution_id
        self.intensity = intensity
        self.variance = variance

        self.current_time = start_triggering
        self.count_triggering = 0

    def get_triggering_time(self) -> datetime:
        return self.current_time
    
    def calculate_next_time(self, base_time: datetime) -> datetime:
        delay = generate_time(self.distribution_id, 1.0 / self.intensity, self.variance)
        return base_time + timedelta(minutes=delay)

    def detect(self, groups: list[Group]) -> ObjectInfo:
        group = np.random.choice(groups)
        object_id = np.random.randint(group.start_object_id, group.end_object_id + 1)

        lifetime = generate_time(
            group.lifetime_info_distribution,
            group.lifetime_info_mean,
            group.lifetime_info_variance
        )
        relevance_time = self.current_time + timedelta(minutes=lifetime)
        
        self.count_triggering += 1

        detected_object_info = ObjectInfo(
            group_id=group.group_id,
            object_id=object_id,
            detector_id=self.sensor_id,
            detector_triggered_count=self.count_triggering,
            detection_time=self.current_time,
            relevance_time=relevance_time
        )
        
        self.current_time = self.calculate_next_time(self.current_time)
        
        return detected_object_info