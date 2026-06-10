from dataclasses import dataclass
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sqlalchemy import text

from db.database import SessionLocal


PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = PROJECT_ROOT / "artifacts" / "analytics"
WAITING_OUTPUT_PATH = OUTPUT_DIR / "average_waiting_time.png"
QUEUE_LENGTH_OUTPUT_PATH = OUTPUT_DIR / "average_queue_length.png"


@dataclass
class QueueMetric:
    point_id: int
    point_name: str
    average_wait_minutes: float
    average_queue_length: float


QUERY = text(
    """
    WITH bounds AS (
        SELECT
            MIN(action_time) AS started_at,
            MAX(action_time) AS finished_at
        FROM message_events
    ),
    waiting_intervals AS (
        SELECT
            waiting.node_id,
            waiting.action_time AS waiting_started,
            COALESCE(
                (
                    SELECT next_event.action_time
                    FROM message_events AS next_event
                    WHERE next_event.message_id = waiting.message_id
                      AND next_event.node_id = waiting.node_id
                      AND next_event.event_id > waiting.event_id
                      AND next_event.action_id IN (3, 5)
                    ORDER BY next_event.event_id
                    LIMIT 1
                ),
                bounds.finished_at
            ) AS waiting_finished
        FROM message_events AS waiting
        CROSS JOIN bounds
        WHERE waiting.action_id = 2
    ),
    metrics AS (
        SELECT
            intervals.node_id,
            AVG(EXTRACT(EPOCH FROM (
                intervals.waiting_finished - intervals.waiting_started
            ))) / 60.0 AS average_wait_minutes,
            SUM(EXTRACT(EPOCH FROM (
                intervals.waiting_finished - intervals.waiting_started
            ))) / NULLIF(
                EXTRACT(EPOCH FROM (bounds.finished_at - bounds.started_at)),
                0
            ) AS average_queue_length
        FROM waiting_intervals AS intervals
        CROSS JOIN bounds
        GROUP BY intervals.node_id, bounds.started_at, bounds.finished_at
    )
    SELECT
        points.point_id,
        nodes.node_name,
        COALESCE(metrics.average_wait_minutes, 0.0),
        COALESCE(metrics.average_queue_length, 0.0)
    FROM processing_points AS points
    JOIN nodes ON nodes.node_id = points.point_id
    LEFT JOIN metrics ON metrics.node_id = points.point_id
    ORDER BY points.point_id
    """
)


def load_queue_metrics() -> list[QueueMetric]:
    with SessionLocal() as session:
        rows = session.execute(QUERY).all()
    return [
        QueueMetric(
            point_id=row.point_id,
            point_name=row.node_name,
            average_wait_minutes=float(row[2]),
            average_queue_length=float(row[3]),
        )
        for row in rows
    ]


def draw_queue_metrics(
    metrics: list[QueueMetric],
    waiting_output_path: Path = WAITING_OUTPUT_PATH,
    queue_length_output_path: Path = QUEUE_LENGTH_OUTPUT_PATH,
) -> tuple[Path, Path]:
    waiting_figure, queue_length_figure = create_queue_metrics_charts(metrics)
    waiting_output_path.parent.mkdir(parents=True, exist_ok=True)
    queue_length_output_path.parent.mkdir(parents=True, exist_ok=True)
    waiting_figure.savefig(waiting_output_path, dpi=140)
    queue_length_figure.savefig(queue_length_output_path, dpi=140)
    plt.close(waiting_figure)
    plt.close(queue_length_figure)
    return waiting_output_path, queue_length_output_path


def create_queue_metrics_charts(metrics: list[QueueMetric]):
    if not metrics:
        raise ValueError("В БД нет пунктов обработки")

    labels = [metric.point_name for metric in metrics]
    waiting_values = [metric.average_wait_minutes for metric in metrics]
    queue_values = [metric.average_queue_length for metric in metrics]

    waiting_figure = create_bar_chart(
        labels,
        waiting_values,
        "Среднее время ожидания по пунктам обработки",
        "Минуты",
        "#4c72b0",
    )
    queue_length_figure = create_bar_chart(
        labels,
        queue_values,
        "Средняя длина очереди по пунктам обработки",
        "Количество сообщений",
        "#dd8452",
    )
    return waiting_figure, queue_length_figure


def create_bar_chart(
    labels: list[str],
    values: list[float],
    title: str,
    ylabel: str,
    color: str,
):
    figure, axis = plt.subplots(figsize=(12, 6))
    bars = axis.bar(labels, values, color=color)
    axis.set_title(title)
    axis.set_ylabel(ylabel)
    axis.tick_params(axis="x", rotation=25)
    axis.grid(axis="y", alpha=0.3)
    axis.bar_label(bars, fmt="%.2f", padding=3)
    figure.tight_layout()
    return figure


def main() -> None:
    metrics = load_queue_metrics()
    waiting_output_path, queue_length_output_path = draw_queue_metrics(metrics)
    for metric in metrics:
        print(
            f"{metric.point_name}: "
            f"среднее ожидание={metric.average_wait_minutes:.2f} мин, "
            f"средняя длина очереди={metric.average_queue_length:.2f}"
        )
    print(f"Диаграмма среднего времени ожидания сохранена: {waiting_output_path}")
    print(f"Диаграмма средней длины очереди сохранена: {queue_length_output_path}")


if __name__ == "__main__":
    main()
