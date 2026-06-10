import argparse
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sqlalchemy import text

from db.database import SessionLocal


PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = PROJECT_ROOT / "artifacts" / "analytics"
SENSOR_MESSAGES_OUTPUT_PATH = OUTPUT_DIR / "total_generated_messages_over_time.png"
RELEVANCE_OUTPUT_PATH = OUTPUT_DIR / "relevance_over_time.png"
COMPLETENESS_OUTPUT_PATH = OUTPUT_DIR / "information_completeness_over_time.png"
MESSAGE_FLOW_OUTPUT_PATH = OUTPUT_DIR / "message_flow_over_time.png"
DEFAULT_BUCKET_INTERVAL = timedelta(hours=1)

_DURATION_TOKEN = re.compile(
    r"(?P<value>\d+(?:\.\d+)?)(?P<unit>ms|[smhd])",
    re.IGNORECASE,
)
_DURATION_MULTIPLIERS = {
    "ms": 0.001,
    "s": 1.0,
    "m": 60.0,
    "h": 3600.0,
    "d": 86400.0,
}


@dataclass
class SensorTimeMetric:
    bucket_index: int
    bucket_start: datetime
    sensor_id: int
    sensor_name: str
    messages_count: int


@dataclass
class RelevanceTimeMetric:
    bucket_index: int
    bucket_start: datetime
    generated_in_bucket: int
    generated_messages: int
    relevant_messages: int
    delivered_outdated_messages: int
    dropped_messages: int
    relevant_in_bucket: int
    delivered_outdated_in_bucket: int
    dropped_in_bucket: int
    remaining_messages: int

    @property
    def outdated_messages(self) -> int:
        return self.delivered_outdated_messages + self.dropped_messages

    @property
    def delivered_in_bucket(self) -> int:
        return self.relevant_in_bucket + self.delivered_outdated_in_bucket

    @property
    def relevant_percent(self) -> float:
        if not self.generated_messages:
            return 0.0
        return self.relevant_messages / self.generated_messages * 100.0

    @property
    def outdated_percent(self) -> float:
        if not self.generated_messages:
            return 0.0
        return self.outdated_messages / self.generated_messages * 100.0

    @property
    def remaining_percent(self) -> float:
        if not self.generated_messages:
            return 0.0
        return self.remaining_messages / self.generated_messages * 100.0


@dataclass
class CompletenessTimeMetric:
    bucket_index: int
    bucket_start: datetime
    total_objects: int
    informed_objects: int

    @property
    def completeness_percent(self) -> float:
        if not self.total_objects:
            return 0.0
        return self.informed_objects / self.total_objects * 100.0


BUCKETS_CTE = """
WITH bucket_parameters AS (
    SELECT
        CAST(:bucket_seconds AS DOUBLE PRECISION) AS bucket_seconds,
        CAST(:bucket_seconds AS DOUBLE PRECISION) * INTERVAL '1 second'
            AS bucket_interval
),
data_bounds AS (
    SELECT
        MIN(messages.detection_time) AS started_at,
        GREATEST(
            MAX(messages.detection_time),
            (SELECT MAX(action_time) FROM message_events)
        ) AS finished_at
    FROM messages
),
bounds AS (
    SELECT
        COALESCE(
            CAST(:analysis_start AS TIMESTAMP),
            data_bounds.started_at
        ) AS started_at,
        COALESCE(
            CAST(:analysis_end AS TIMESTAMP),
            data_bounds.finished_at
        ) AS finished_at
    FROM data_bounds
),
bucket_bounds AS (
    SELECT
        started_at,
        finished_at,
        bucket_parameters.bucket_interval,
        GREATEST(
            1,
            CEIL(
                EXTRACT(EPOCH FROM (finished_at - started_at))
                / bucket_parameters.bucket_seconds
            )::BIGINT
        ) AS bucket_count
    FROM bounds
    CROSS JOIN bucket_parameters
    WHERE started_at IS NOT NULL
      AND finished_at IS NOT NULL
),
buckets AS (
    SELECT
        bucket_index,
        started_at + bucket_index * bucket_interval AS bucket_start,
        LEAST(
            started_at + (bucket_index + 1) * bucket_interval,
            finished_at
        ) AS bucket_end,
        bucket_index = bucket_count - 1 AS is_last
    FROM bucket_bounds
    CROSS JOIN LATERAL generate_series(0, bucket_count - 1) AS bucket_index
)
"""


SENSOR_TIME_QUERY = text(
    BUCKETS_CTE
    + """
SELECT
    buckets.bucket_index,
    buckets.bucket_start,
    sensors.sensor_id,
    nodes.node_name,
    COUNT(messages.message_id) AS messages_count
FROM buckets
CROSS JOIN sensors
JOIN nodes ON nodes.node_id = sensors.sensor_id
LEFT JOIN messages
    ON messages.sensor_id = sensors.sensor_id
   AND messages.detection_time >= buckets.bucket_start
   AND (
        messages.detection_time < buckets.bucket_end
        OR (
            buckets.is_last
            AND messages.detection_time = buckets.bucket_end
        )
   )
GROUP BY
    buckets.bucket_index,
    buckets.bucket_start,
    sensors.sensor_id,
    nodes.node_name
ORDER BY buckets.bucket_index, sensors.sensor_id
"""
)


RELEVANCE_TIME_QUERY = text(
    BUCKETS_CTE
    + """
, terminal_events AS (
    SELECT DISTINCT ON (events.message_id)
        events.message_id,
        events.action_time,
        messages.relevance_time
    FROM message_events AS events
    JOIN processing_points AS points ON points.point_id = events.node_id
    JOIN nodes ON nodes.node_id = points.point_id
    JOIN messages ON messages.message_id = events.message_id
    WHERE nodes.next_node_id IS NULL
      AND events.action_id = 4
    ORDER BY events.message_id, events.action_time DESC, events.event_id DESC
),
dropped_events AS (
    SELECT DISTINCT ON (events.message_id)
        events.message_id,
        events.action_time
    FROM message_events AS events
    WHERE events.action_id = 5
    ORDER BY events.message_id, events.action_time, events.event_id
),
outcomes AS (
    SELECT DISTINCT ON (message_id)
        message_id,
        outcome_time,
        outcome_type
    FROM (
        SELECT
            terminal_events.message_id,
            terminal_events.action_time AS outcome_time,
            CASE
                WHEN terminal_events.action_time <= terminal_events.relevance_time
                    THEN 'relevant'
                ELSE 'delivered_outdated'
            END AS outcome_type
        FROM terminal_events
        UNION ALL
        SELECT
            dropped_events.message_id,
            dropped_events.action_time AS outcome_time,
            'dropped' AS outcome_type
        FROM dropped_events
    ) AS all_outcomes
    ORDER BY message_id, outcome_time
)
SELECT
    buckets.bucket_index,
    buckets.bucket_start,
    COUNT(messages.message_id) FILTER (
        WHERE messages.detection_time >= buckets.bucket_start
    ) AS generated_in_bucket,
    COUNT(messages.message_id) AS generated_messages,
    COUNT(outcomes.message_id) FILTER (
        WHERE outcomes.outcome_type = 'relevant'
    ) AS relevant_messages,
    COUNT(outcomes.message_id) FILTER (
        WHERE outcomes.outcome_type = 'delivered_outdated'
    ) AS delivered_outdated_messages,
    COUNT(outcomes.message_id) FILTER (
        WHERE outcomes.outcome_type = 'dropped'
    ) AS dropped_messages,
    COUNT(outcomes.message_id) FILTER (
        WHERE outcomes.outcome_type = 'relevant'
          AND outcomes.outcome_time >= buckets.bucket_start
    ) AS relevant_in_bucket,
    COUNT(outcomes.message_id) FILTER (
        WHERE outcomes.outcome_type = 'delivered_outdated'
          AND outcomes.outcome_time >= buckets.bucket_start
    ) AS delivered_outdated_in_bucket,
    COUNT(outcomes.message_id) FILTER (
        WHERE outcomes.outcome_type = 'dropped'
          AND outcomes.outcome_time >= buckets.bucket_start
    ) AS dropped_in_bucket
FROM buckets
LEFT JOIN messages
    ON (
        messages.detection_time < buckets.bucket_end
        OR (
            buckets.is_last
            AND messages.detection_time = buckets.bucket_end
        )
    )
LEFT JOIN outcomes
    ON outcomes.message_id = messages.message_id
   AND (
        outcomes.outcome_time < buckets.bucket_end
        OR (
            buckets.is_last
            AND outcomes.outcome_time = buckets.bucket_end
        )
   )
GROUP BY buckets.bucket_index, buckets.bucket_start
ORDER BY buckets.bucket_index
"""
)


COMPLETENESS_TIME_QUERY = text(
    BUCKETS_CTE
    + """
, configured_objects AS (
    SELECT
        groups.group_id,
        object_ids.object_id
    FROM group_objects AS groups
    CROSS JOIN LATERAL generate_series(
        groups.start_object_id,
        groups.end_object_id
    ) AS object_ids(object_id)
),
terminal_events AS (
    SELECT
        messages.group_id,
        messages.object_id,
        messages.relevance_time,
        events.action_time
    FROM message_events AS events
    JOIN messages ON messages.message_id = events.message_id
    JOIN nodes ON nodes.node_id = events.node_id
    WHERE events.action_id = 4
      AND nodes.next_node_id IS NULL
),
total_objects AS (
    SELECT COUNT(*) AS objects_count
    FROM configured_objects
)
SELECT
    buckets.bucket_index,
    buckets.bucket_start,
    total_objects.objects_count AS total_objects,
    COUNT(DISTINCT (
        terminal_events.group_id,
        terminal_events.object_id
    )) FILTER (
        WHERE terminal_events.group_id IS NOT NULL
    ) AS informed_objects
FROM buckets
CROSS JOIN total_objects
LEFT JOIN terminal_events
    ON (
        terminal_events.action_time < buckets.bucket_end
        OR (
            buckets.is_last
            AND terminal_events.action_time = buckets.bucket_end
        )
    )
   AND terminal_events.relevance_time >= buckets.bucket_end
GROUP BY
    buckets.bucket_index,
    buckets.bucket_start,
    total_objects.objects_count
ORDER BY buckets.bucket_index
"""
)


def bucket_interval_seconds(bucket_interval: timedelta) -> float:
    if not isinstance(bucket_interval, timedelta):
        raise TypeError("bucket_interval должен иметь тип datetime.timedelta")

    seconds = bucket_interval.total_seconds()
    if seconds <= 0:
        raise ValueError("bucket_interval должен быть больше нуля")
    return seconds


def parse_bucket_interval(value: str) -> timedelta:
    normalized = re.sub(r"\s+", "", value).lower()
    if not normalized:
        raise argparse.ArgumentTypeError("интервал не может быть пустым")

    position = 0
    total_seconds = 0.0
    for match in _DURATION_TOKEN.finditer(normalized):
        if match.start() != position:
            raise argparse.ArgumentTypeError(
                f"неверный формат интервала: {value!r}"
            )
        total_seconds += (
            float(match.group("value"))
            * _DURATION_MULTIPLIERS[match.group("unit")]
        )
        position = match.end()

    if position != len(normalized) or total_seconds <= 0:
        raise argparse.ArgumentTypeError(
            "задайте положительный интервал, например 30m, 1h30m или 2d"
        )
    return timedelta(seconds=total_seconds)


def format_bucket_interval(bucket_interval: timedelta) -> str:
    total_seconds = bucket_interval_seconds(bucket_interval)
    if total_seconds < 1:
        return f"{total_seconds * 1000:g} мс"
    if total_seconds < 60:
        return f"{total_seconds:g} с"
    if total_seconds < 3600:
        return f"{total_seconds / 60:g} мин"
    if total_seconds < 86400:
        return f"{total_seconds / 3600:g} ч"
    return f"{total_seconds / 86400:g} сут"


def _bucket_query_parameters(
    bucket_interval: timedelta,
    analysis_start: datetime | None = None,
    analysis_end: datetime | None = None,
) -> dict[str, object]:
    if (
        analysis_start is not None
        and analysis_end is not None
        and analysis_end <= analysis_start
    ):
        raise ValueError(
            "Время окончания аналитики должно быть позже времени начала"
        )
    return {
        "bucket_seconds": bucket_interval_seconds(bucket_interval),
        "analysis_start": analysis_start,
        "analysis_end": analysis_end,
    }


def load_sensor_time_metrics(
    bucket_interval: timedelta = DEFAULT_BUCKET_INTERVAL,
    analysis_start: datetime | None = None,
    analysis_end: datetime | None = None,
) -> list[SensorTimeMetric]:
    with SessionLocal() as session:
        rows = session.execute(
            SENSOR_TIME_QUERY,
            _bucket_query_parameters(
                bucket_interval,
                analysis_start,
                analysis_end,
            ),
        ).all()
    return [
        SensorTimeMetric(
            bucket_index=int(row.bucket_index),
            bucket_start=row.bucket_start,
            sensor_id=int(row.sensor_id),
            sensor_name=row.node_name,
            messages_count=int(row.messages_count),
        )
        for row in rows
    ]


def load_relevance_time_metrics(
    bucket_interval: timedelta = DEFAULT_BUCKET_INTERVAL,
    analysis_start: datetime | None = None,
    analysis_end: datetime | None = None,
) -> list[RelevanceTimeMetric]:
    with SessionLocal() as session:
        rows = session.execute(
            RELEVANCE_TIME_QUERY,
            _bucket_query_parameters(
                bucket_interval,
                analysis_start,
                analysis_end,
            ),
        ).all()

    return [
        RelevanceTimeMetric(
            bucket_index=int(row.bucket_index),
            bucket_start=row.bucket_start,
            generated_in_bucket=int(row.generated_in_bucket),
            generated_messages=int(row.generated_messages),
            relevant_messages=int(row.relevant_messages),
            delivered_outdated_messages=int(row.delivered_outdated_messages),
            dropped_messages=int(row.dropped_messages),
            relevant_in_bucket=int(row.relevant_in_bucket),
            delivered_outdated_in_bucket=int(row.delivered_outdated_in_bucket),
            dropped_in_bucket=int(row.dropped_in_bucket),
            remaining_messages=(
                int(row.generated_messages)
                - int(row.relevant_messages)
                - int(row.delivered_outdated_messages)
                - int(row.dropped_messages)
            ),
        )
        for row in rows
    ]


def load_completeness_time_metrics(
    bucket_interval: timedelta = DEFAULT_BUCKET_INTERVAL,
    analysis_start: datetime | None = None,
    analysis_end: datetime | None = None,
) -> list[CompletenessTimeMetric]:
    with SessionLocal() as session:
        rows = session.execute(
            COMPLETENESS_TIME_QUERY,
            _bucket_query_parameters(
                bucket_interval,
                analysis_start,
                analysis_end,
            ),
        ).all()
    return [
        CompletenessTimeMetric(
            bucket_index=int(row.bucket_index),
            bucket_start=row.bucket_start,
            total_objects=int(row.total_objects),
            informed_objects=int(row.informed_objects),
        )
        for row in rows
    ]


def configure_time_axis(axis, bucket_starts: list[datetime]) -> None:
    positions = list(range(len(bucket_starts)))
    tick_step = max(1, len(positions) // 8)
    tick_positions = positions[::tick_step]
    axis.set_xticks(
        tick_positions,
        [bucket_starts[position].strftime("%d.%m\n%H:%M") for position in tick_positions],
    )
    axis.set_xlabel("Время симуляции")


def draw_sensor_messages_chart(
    metrics: list[SensorTimeMetric],
    output_path: Path = SENSOR_MESSAGES_OUTPUT_PATH,
    bucket_interval: timedelta = DEFAULT_BUCKET_INTERVAL,
) -> Path:
    figure = create_sensor_messages_chart(metrics, bucket_interval)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output_path, dpi=140)
    plt.close(figure)
    return output_path


def create_sensor_messages_chart(
    metrics: list[SensorTimeMetric],
    bucket_interval: timedelta = DEFAULT_BUCKET_INTERVAL,
):
    if not metrics:
        raise ValueError("В БД нет сообщений датчиков")

    bucket_starts = sorted({metric.bucket_start for metric in metrics})
    values = defaultdict(int)
    for metric in metrics:
        values[metric.bucket_start] += metric.messages_count

    positions = list(range(len(bucket_starts)))
    messages_count = [values[bucket_start] for bucket_start in bucket_starts]
    figure, axis = plt.subplots(figsize=(14, 7))
    axis.bar(positions, messages_count, width=0.85, color="#4c72b0")

    interval_label = format_bucket_interval(bucket_interval)
    axis.set_title(
        "Общее число сообщений, сгенерированных всеми датчиками "
        f"за интервал {interval_label}"
    )
    axis.set_ylabel("Количество сообщений за интервал")
    axis.grid(axis="y", alpha=0.3)
    configure_time_axis(axis, bucket_starts)
    figure.tight_layout()
    return figure


def draw_relevance_chart(
    metrics: list[RelevanceTimeMetric],
    output_path: Path = RELEVANCE_OUTPUT_PATH,
) -> Path:
    figure = create_relevance_chart(metrics)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output_path, dpi=140)
    plt.close(figure)
    return output_path


def create_relevance_chart(metrics: list[RelevanceTimeMetric]):
    if not metrics:
        raise ValueError("В БД нет завершённых временных интервалов")

    bucket_starts = [metric.bucket_start for metric in metrics]
    positions = list(range(len(metrics)))
    relevant_values = [metric.relevant_percent for metric in metrics]
    outdated_values = [metric.outdated_percent for metric in metrics]
    remaining_values = [metric.remaining_percent for metric in metrics]

    figure, axis = plt.subplots(figsize=(14, 7))
    axis.bar(
        positions,
        relevant_values,
        width=0.85,
        color="#55a868",
        label="Сохранили актуальность",
    )
    axis.bar(
        positions,
        outdated_values,
        bottom=relevant_values,
        width=0.85,
        color="#c44e52",
        label="Утратили актуальность",
    )
    axis.bar(
        positions,
        remaining_values,
        bottom=[
            relevant + outdated
            for relevant, outdated in zip(relevant_values, outdated_values)
        ],
        width=0.85,
        color="#4c72b0",
        label="Остались в системе",
    )
    axis.set_title("Состояние информации в процессе моделирования")
    axis.set_ylabel("Доля сообщений, %")
    axis.set_ylim(0, 100)
    axis.grid(axis="y", alpha=0.3)
    axis.legend()
    configure_time_axis(axis, bucket_starts)
    figure.tight_layout()
    return figure


def draw_completeness_chart(
    metrics: list[CompletenessTimeMetric],
    output_path: Path = COMPLETENESS_OUTPUT_PATH,
) -> Path:
    figure = create_completeness_chart(metrics)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output_path, dpi=140)
    plt.close(figure)
    return output_path


def create_completeness_chart(metrics: list[CompletenessTimeMetric]):
    if not metrics:
        raise ValueError("В БД нет сведений об объектах")

    bucket_starts = [metric.bucket_start for metric in metrics]
    positions = list(range(len(metrics)))
    completeness_values = [metric.completeness_percent for metric in metrics]

    figure, axis = plt.subplots(figsize=(14, 7))
    axis.step(
        positions,
        completeness_values,
        where="post",
        color="#4c72b0",
        linewidth=2.4,
        label="Актуальная информация в ЦПОД",
    )
    axis.fill_between(
        positions,
        completeness_values,
        step="post",
        color="#4c72b0",
        alpha=0.18,
    )
    axis.axhline(
        100,
        color="#c44e52",
        linestyle="--",
        linewidth=1.8,
        label="Максимальная полнота",
    )
    axis.set_title("Полнота актуальной информации в ЦПОД")
    axis.set_ylabel("Объекты с актуальной информацией, %")
    axis.set_ylim(0, 100)
    axis.grid(axis="y", alpha=0.3)
    axis.legend()
    configure_time_axis(axis, bucket_starts)

    figure.tight_layout()
    return figure


def draw_message_flow_chart(
    metrics: list[RelevanceTimeMetric],
    output_path: Path = MESSAGE_FLOW_OUTPUT_PATH,
) -> Path:
    figure = create_message_flow_chart(metrics)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output_path, dpi=140)
    plt.close(figure)
    return output_path


def create_message_flow_chart(metrics: list[RelevanceTimeMetric]):
    if not metrics:
        raise ValueError("В БД нет временных интервалов для анализа потока")

    bucket_starts = [metric.bucket_start for metric in metrics]
    positions = list(range(len(metrics)))
    generated_values = [metric.generated_in_bucket for metric in metrics]
    delivered_values = [metric.delivered_in_bucket for metric in metrics]
    dropped_values = [metric.dropped_in_bucket for metric in metrics]

    figure, axis = plt.subplots(figsize=(14, 7))
    width = 0.26
    axis.bar(
        [position - width for position in positions],
        generated_values,
        width=width,
        color="#4c72b0",
        label="Сформировано",
    )
    axis.bar(
        positions,
        delivered_values,
        width=width,
        color="#55a868",
        label="Доставлено в ЦПОД",
    )
    axis.bar(
        [position + width for position in positions],
        dropped_values,
        width=width,
        color="#c44e52",
        label="Отброшено",
    )
    axis.set_title("Динамика потока информационных сообщений")
    axis.set_ylabel("Количество сообщений за интервал")
    axis.grid(axis="y", alpha=0.3)
    axis.legend()
    configure_time_axis(axis, bucket_starts)
    figure.tight_layout()
    return figure


def main(bucket_interval: timedelta = DEFAULT_BUCKET_INTERVAL) -> None:
    sensor_metrics = load_sensor_time_metrics(bucket_interval)
    relevance_metrics = load_relevance_time_metrics(bucket_interval)
    completeness_metrics = load_completeness_time_metrics(bucket_interval)

    sensor_path = draw_sensor_messages_chart(
        sensor_metrics,
        bucket_interval=bucket_interval,
    )
    relevance_path = draw_relevance_chart(relevance_metrics)
    completeness_path = draw_completeness_chart(completeness_metrics)
    flow_path = draw_message_flow_chart(relevance_metrics)

    sensor_totals = defaultdict(int)
    for metric in sensor_metrics:
        sensor_totals[metric.sensor_name] += metric.messages_count
    for sensor_name, messages_count in sensor_totals.items():
        print(f"{sensor_name}: сообщений={messages_count}")

    final_relevance = relevance_metrics[-1]
    print(
        "Состояние информации: "
        f"актуальные={final_relevance.relevant_messages} "
        f"({final_relevance.relevant_percent:.2f}%), "
        f"утратившие актуальность={final_relevance.outdated_messages} "
        f"({final_relevance.outdated_percent:.2f}%), "
        f"оставшиеся в системе={final_relevance.remaining_messages} "
        f"({final_relevance.remaining_percent:.2f}%)"
    )

    final_completeness = completeness_metrics[-1]
    print(
        "Полнота актуальной информации в ЦПОД: "
        f"{final_completeness.informed_objects}/"
        f"{final_completeness.total_objects} объектов "
        f"({final_completeness.completeness_percent:.2f}%)"
    )
    print(f"Гистограмма сообщений сохранена: {sensor_path}")
    print(f"График актуальности сохранён: {relevance_path}")
    print(f"График полноты сохранён: {completeness_path}")
    print(f"График потока сообщений сохранён: {flow_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Расчёт временных метрик информационного обеспечения"
    )
    parser.add_argument(
        "--interval",
        type=parse_bucket_interval,
        default=DEFAULT_BUCKET_INTERVAL,
        metavar="DURATION",
        help="размер временного интервала: 30m, 1h30m, 2h, 1d (по умолчанию: 1h)",
    )
    arguments = parser.parse_args()
    main(arguments.interval)
