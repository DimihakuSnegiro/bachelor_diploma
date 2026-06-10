import random
from datetime import datetime
from math import floor
from typing import Dict, Iterable, Tuple
from domain.group import Group
from utils.generate_time import generate_time, generate_value

class Sensor:
    def __init__(
        self,
        sensor_id: int,
        start_detection: datetime,
        distribution_id: int,
        expected_value: float,
        variance: float,
        available_group_ids: Iterable[int] | None = None,
        selection_distribution_id: int = 1,
        selection_mean: float = 1.0,
        selection_variance: float = 0.0,
    ):
        self.sensor_id = sensor_id
        self.start_detection = start_detection
        self.last_detection = start_detection
        self.distribution_id = distribution_id
        self.expected_value = expected_value
        self.variance = variance
        self.available_group_ids = (
            None
            if available_group_ids is None
            else tuple(available_group_ids)
        )
        self.selection_distribution_id = selection_distribution_id
        self.selection_mean = selection_mean
        self.selection_variance = selection_variance
        self.trigger_count = 0

    def select_group(self, groups_by_id: Dict[int, Group]) -> Group:
        available_group_ids = self._available_group_ids(groups_by_id)
        if not available_group_ids:
            raise ValueError(
                f"Sensor {self.sensor_id} has no available object groups"
            )

        missing_group_ids = [
            group_id
            for group_id in available_group_ids
            if group_id not in groups_by_id
        ]
        if missing_group_ids:
            raise ValueError(
                f"Sensor {self.sensor_id} references unknown groups: "
                f"{', '.join(map(str, missing_group_ids))}"
            )

        selectivity = generate_value(
            self.selection_distribution_id,
            self.selection_mean,
            self.selection_variance,
        )
        group_count = len(available_group_ids)
        position = min(group_count, max(1, floor(selectivity + 0.5)))
        group_id = available_group_ids[position - 1]
        return groups_by_id[group_id]

    def choose_object_from_group(self, group: Group) -> int:
        if group.start_object_id is None or group.end_object_id is None:
            raise ValueError(
                f"Group {group.group_id} has an incomplete object id range"
            )
        if group.start_object_id > group.end_object_id:
            raise ValueError(
                f"Group {group.group_id} has an invalid object id range: "
                f"{group.start_object_id}..{group.end_object_id}"
            )
        return random.randint(group.start_object_id, group.end_object_id)

    def detect(self, groups: Dict[int, Group]) -> Tuple[int, int]:
        group = self.select_group(groups)
        object_id = self.choose_object_from_group(group)
        self.trigger_count += 1
        return group.group_id, object_id

    def _available_group_ids(self, groups_by_id: Dict[int, Group]) -> Tuple[int, ...]:
        if self.available_group_ids is None:
            return tuple(sorted(groups_by_id))
        return self.available_group_ids

    def get_trigger_count(self) -> int:
        return self.trigger_count

    def get_next_trigger(self):
        delay = generate_time(self.distribution_id, self.expected_value, self.variance)
        self.last_detection = self.last_detection + delay
        return self.last_detection
