import psycopg2
from psycopg2.extras import execute_values
from typing import List, Tuple

from settings import DB_CONFIG

_QUERY = """
    INSERT INTO messages (
        group_id, object_id, sensor_id, trigger_number,
        source_id, location_point_id, action_id, action_time, relevance_time
    )
    VALUES %s
"""


class PostgresEventWriter:
    def __enter__(self) -> 'PostgresEventWriter':
        self._conn = psycopg2.connect(**DB_CONFIG)
        return self

    def write(self, events: List[Tuple]) -> None:
        with self._conn.cursor() as cursor:
            execute_values(cursor, _QUERY, events)
        self._conn.commit()

    def __exit__(self, *args) -> None:
        self._conn.close()
