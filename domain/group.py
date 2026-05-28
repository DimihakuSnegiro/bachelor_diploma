from dataclasses import dataclass

from utils.distributions import Distribution


@dataclass
class Group:
    group_id: int
    start_object_id: int
    end_object_id: int
    distribution: Distribution
