import psycopg2
from psycopg2.extras import execute_values
from typing import List, Tuple

from settings import DB_CONFIG

# tuple layout (from base_event.to_tuple):
# 0: group_id  1: object_id  2: sensor_id  3: trigger_number
# 4: detection_time  5: relevance_time
# 6: source_id  7: location_point_id  8: action_id  9: action_time

_MESSAGES_QUERY = """
    INSERT INTO messages (
        group_id, object_id, sensor_id, trigger_number,
        detection_time, relevance_time
    )
    VALUES %s
    ON CONFLICT (group_id, object_id, sensor_id, trigger_number)
        DO UPDATE SET detection_time = EXCLUDED.detection_time
    RETURNING message_id, group_id, object_id, sensor_id, trigger_number
"""

_EVENTS_QUERY = """
    INSERT INTO message_events (
        message_id, source_id, location_point_id, action_id, action_time
    )
    VALUES %s
"""


class PostgresEventWriter:
    def __enter__(self) -> 'PostgresEventWriter':
        self._conn = psycopg2.connect(**DB_CONFIG)
        return self

    def write(self, events: List[Tuple]) -> None:
        # Отфильтровываем dummy-события (detection без реального обнаружения)
        valid = [e for e in events if e[0] is not None]
        if not valid:
            return

        # Дедупликация: одна строка в messages на задачу
        seen: set = set()
        msg_data: List[Tuple] = []
        for e in valid:
            key = (e[0], e[1], e[2], e[3])
            if key not in seen:
                seen.add(key)
                msg_data.append((e[0], e[1], e[2], e[3], e[4], e[5]))

        with self._conn.cursor() as cursor:
            rows = execute_values(cursor, _MESSAGES_QUERY, msg_data, fetch=True)
            id_map = {(r[1], r[2], r[3], r[4]): r[0] for r in rows}

        event_data: List[Tuple] = []
        for e in valid:
            message_id = id_map[(e[0], e[1], e[2], e[3])]
            event_data.append((message_id, e[6], e[7], e[8], e[9]))

        with self._conn.cursor() as cursor:
            execute_values(cursor, _EVENTS_QUERY, event_data)

        self._conn.commit()

    def __exit__(self, *args) -> None:
        self._conn.close()
