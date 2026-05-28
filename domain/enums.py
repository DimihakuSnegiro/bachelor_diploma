from enum import Enum


class EventCode(Enum):
    DETECTION = 1
    WAITING_IN_QUEUE = 2
    START_PROCESSING = 3
    END_PROCESSING = 4
    EXPIRED_DATA_DROPPED = 5
