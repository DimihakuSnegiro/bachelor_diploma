from typing import Protocol, List, Tuple


class EventWriter(Protocol):
    def write(self, events: List[Tuple]) -> None: ...
