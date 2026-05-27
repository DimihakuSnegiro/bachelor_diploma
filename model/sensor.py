import random
from datetime import datetime
from utils.generate_time import generate_time

class Sensor:
    def __init__(self, start_detection: datetime, distribution_id: int, expected_value: float, variance: float):
        self.start_detection = start_detection
        self.last_detection = start_detection
        self.distribution_id = distribution_id
        self.expected_value = expected_value
        self.variance = variance
        self.trigger_count = 0

    def detect(self, objects):
        if not objects:
            return None, self.trigger_count
        self.trigger_count += 1
        return random.choice(objects), self.trigger_count

    def get_next_trigger(self):
        delay = generate_time(self.distribution_id, self.expected_value, self.variance)
        self.last_detection = self.last_detection + delay
        return self.last_detection
