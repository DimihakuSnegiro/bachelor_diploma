from dataclasses import dataclass

@dataclass
class Group:
    group_id: int
    start_object_id: int
    end_object_id: int
    lifetime_info_distribution: int
    lifetime_info_mean: float
    lifetime_info_variance: float