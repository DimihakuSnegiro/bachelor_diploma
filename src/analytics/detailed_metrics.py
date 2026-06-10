from dataclasses import dataclass
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sqlalchemy import text

from db.database import SessionLocal


PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = PROJECT_ROOT / "artifacts" / "analytics"
LATENCY_OUTPUT_PATH = OUTPUT_DIR / "delivery_latency_by_sensor.png"


@dataclass(frozen=True)
class LatencyMetric:
    sensor_id: int
    sensor_name: str
    delivered_messages: int
    average_minutes: float
    median_minutes: float
    percentile_95_minutes: float
    maximum_minutes: float


QUERY = text(
    """
    WITH terminal_events AS (
        SELECT DISTINCT ON (events.message_id)
            events.message_id,
            events.action_time
        FROM message_events AS events
        JOIN nodes ON nodes.node_id = events.node_id
        WHERE events.action_id = 4
          AND nodes.next_node_id IS NULL
        ORDER BY events.message_id, events.action_time, events.event_id
    ),
    latency AS (
        SELECT
            messages.sensor_id,
            EXTRACT(EPOCH FROM (
                terminal_events.action_time - messages.detection_time
            )) / 60.0 AS delivery_minutes
        FROM messages
        JOIN terminal_events
          ON terminal_events.message_id = messages.message_id
    )
    SELECT
        sensors.sensor_id,
        nodes.node_name,
        COUNT(latency.delivery_minutes) AS delivered_messages,
        COALESCE(AVG(latency.delivery_minutes), 0.0) AS average_minutes,
        COALESCE(
            PERCENTILE_CONT(0.5) WITHIN GROUP (
                ORDER BY latency.delivery_minutes
            ),
            0.0
        ) AS median_minutes,
        COALESCE(
            PERCENTILE_CONT(0.95) WITHIN GROUP (
                ORDER BY latency.delivery_minutes
            ),
            0.0
        ) AS percentile_95_minutes,
        COALESCE(MAX(latency.delivery_minutes), 0.0) AS maximum_minutes
    FROM sensors
    JOIN nodes ON nodes.node_id = sensors.sensor_id
    LEFT JOIN latency ON latency.sensor_id = sensors.sensor_id
    GROUP BY sensors.sensor_id, nodes.node_name
    ORDER BY sensors.sensor_id
    """
)


def load_latency_metrics() -> list[LatencyMetric]:
    with SessionLocal() as session:
        rows = session.execute(QUERY).all()
    return [
        LatencyMetric(
            sensor_id=int(row.sensor_id),
            sensor_name=row.node_name,
            delivered_messages=int(row.delivered_messages),
            average_minutes=float(row.average_minutes),
            median_minutes=float(row.median_minutes),
            percentile_95_minutes=float(row.percentile_95_minutes),
            maximum_minutes=float(row.maximum_minutes),
        )
        for row in rows
    ]


def draw_latency_chart(
    metrics: list[LatencyMetric],
    output_path: Path = LATENCY_OUTPUT_PATH,
) -> Path:
    figure = create_latency_chart(metrics)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output_path, dpi=140)
    plt.close(figure)
    return output_path


def create_latency_chart(metrics: list[LatencyMetric]):
    if not metrics:
        raise ValueError("В БД нет датчиков для анализа задержки")

    labels = [metric.sensor_name for metric in metrics]
    positions = list(range(len(metrics)))
    averages = [metric.average_minutes for metric in metrics]
    percentile_95 = [metric.percentile_95_minutes for metric in metrics]

    figure, axis = plt.subplots(figsize=(14, 7))
    width = 0.38
    axis.bar(
        [position - width / 2 for position in positions],
        averages,
        width=width,
        color="#4c72b0",
        label="Средняя",
    )
    axis.bar(
        [position + width / 2 for position in positions],
        percentile_95,
        width=width,
        color="#dd8452",
        label="95-й процентиль",
    )
    axis.set_title("Сквозная задержка доставки сообщений в ЦПОД")
    axis.set_ylabel("Минуты от обнаружения до завершения обработки")
    axis.set_xticks(positions, labels, rotation=25, ha="right")
    axis.grid(axis="y", alpha=0.3)
    axis.legend()
    figure.tight_layout()
    return figure
