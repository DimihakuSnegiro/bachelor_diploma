from typing import List
from sqlalchemy import insert, text
from db.database import SessionLocal
from db.models import Message

_INSERT_EVENTS = text(
    """
    INSERT INTO message_events (message_id, node_id, action_id, action_time)
    SELECT m.message_id, :node_id, :action_id, :action_time
    FROM messages AS m
    WHERE m.group_id = :group_id
      AND m.object_id = :object_id
      AND m.sensor_id = :sensor_id
      AND m.trigger_number = :trigger_number
    """
)


def reset_dynamics() -> None:
    with SessionLocal() as session:
        with session.begin():
            session.execute(text("TRUNCATE TABLE message_events, messages RESTART IDENTITY"))


def write_dynamics(messages: List[dict], events: List[dict]) -> None:
    if not messages and not events:
        return

    with SessionLocal() as session:
        with session.begin():
            if messages:
                session.execute(insert(Message), messages)
            if events:
                session.execute(_INSERT_EVENTS, events)
