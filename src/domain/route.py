from dataclasses import dataclass, field
from typing import Dict, List

@dataclass
class Route:
    route_id: int
    node_ids: List[int] = field(default_factory=list)
    step_ids: Dict[int, int] = field(default_factory=dict)
