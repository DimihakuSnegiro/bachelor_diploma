import csv
from pathlib import Path

from sqlalchemy import text

from db.database import SessionLocal


PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = PROJECT_ROOT / "artifacts" / "analytics" / "csv"
EVENT_JOURNAL_OUTPUT_PATH = OUTPUT_DIR / "simulation_event_journal.csv"


EVENT_LOG_QUERY = text(
    """
    SELECT
        events.event_id,
        events.message_id,
        ROW_NUMBER() OVER (
            PARTITION BY events.message_id
            ORDER BY events.action_time, events.event_id
        ) AS event_sequence,
        messages.group_id,
        groups.group_name,
        groups.start_object_id,
        groups.end_object_id,
        groups.lifetime_info_distribution AS lifetime_distribution_id,
        lifetime_distributions.distribution_name AS lifetime_distribution_name,
        groups.lifetime_info_mean,
        groups.lifetime_info_variance,
        messages.object_id,
        messages.sensor_id,
        sensor_nodes.node_name AS sensor_name,
        sensors.distribution_id AS sensor_distribution_id,
        sensor_distributions.distribution_name AS sensor_distribution_name,
        sensors.intensity AS sensor_interval_mean,
        sensors.variance AS sensor_interval_variance,
        sensors.selection_distribution_id AS sensor_selection_distribution_id,
        sensor_selection_distributions.distribution_name
            AS sensor_selection_distribution_name,
        sensors.selection_mean AS sensor_selection_mean,
        sensors.selection_variance AS sensor_selection_variance,
        messages.trigger_number,
        messages.detection_time,
        messages.relevance_time,
        events.node_id,
        event_nodes.node_name AS node_name,
        node_types.node_type_name,
        event_nodes.next_node_id,
        next_nodes.node_name AS next_node_name,
        processing_points.distribution_id AS processing_distribution_id,
        processing_distributions.distribution_name AS processing_distribution_name,
        processing_points.expected_value AS processing_time_mean,
        processing_points.variance AS processing_time_variance,
        processing_points.channels,
        events.action_id,
        actions.action_name,
        events.action_time,
        LAG(events.action_time) OVER (
            PARTITION BY events.message_id
            ORDER BY events.action_time, events.event_id
        ) AS previous_action_time
    FROM message_events AS events
    JOIN messages ON messages.message_id = events.message_id
    JOIN group_objects AS groups ON groups.group_id = messages.group_id
    LEFT JOIN distributions AS lifetime_distributions
        ON lifetime_distributions.distribution_id = groups.lifetime_info_distribution
    JOIN sensors ON sensors.sensor_id = messages.sensor_id
    JOIN nodes AS sensor_nodes ON sensor_nodes.node_id = messages.sensor_id
    LEFT JOIN distributions AS sensor_distributions
        ON sensor_distributions.distribution_id = sensors.distribution_id
    LEFT JOIN distributions AS sensor_selection_distributions
        ON sensor_selection_distributions.distribution_id =
            sensors.selection_distribution_id
    JOIN nodes AS event_nodes ON event_nodes.node_id = events.node_id
    JOIN node_types ON node_types.node_type_id = event_nodes.node_type_id
    LEFT JOIN nodes AS next_nodes ON next_nodes.node_id = event_nodes.next_node_id
    LEFT JOIN processing_points
        ON processing_points.point_id = event_nodes.node_id
    LEFT JOIN distributions AS processing_distributions
        ON processing_distributions.distribution_id =
            processing_points.distribution_id
    JOIN action_codes AS actions ON actions.action_id = events.action_id
    ORDER BY events.action_time, events.event_id
    """
)

EVENT_JOURNAL_FIELDS = [
    "event_id",
    "event_sequence",
    "action_time",
    "action_id",
    "action_name",
    "message_id",
    "group_id",
    "group_name",
    "group_object_id_start",
    "group_object_id_end",
    "lifetime_distribution_id",
    "lifetime_distribution_name",
    "lifetime_mean_minutes",
    "lifetime_variance",
    "object_id",
    "sensor_id",
    "sensor_name",
    "sensor_distribution_id",
    "sensor_distribution_name",
    "sensor_interval_mean_minutes",
    "sensor_interval_variance",
    "sensor_selection_distribution_id",
    "sensor_selection_distribution_name",
    "sensor_selection_mean",
    "sensor_selection_variance",
    "trigger_number",
    "detection_time",
    "relevance_time",
    "node_id",
    "node_name",
    "node_type",
    "next_node_id",
    "next_node_name",
    "processing_distribution_id",
    "processing_distribution_name",
    "processing_time_mean_minutes",
    "processing_time_variance",
    "processing_channels",
    "message_age_minutes",
    "elapsed_since_previous_event_minutes",
    "remaining_relevance_minutes",
    "is_relevant_at_event",
]


def _open_csv(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    return path.open("w", encoding="utf-8-sig", newline="")


def _datetime_text(value) -> str:
    return value.isoformat(sep=" ", timespec="microseconds")


def write_event_journal_csv(
    output_path: Path = EVENT_JOURNAL_OUTPUT_PATH,
    session_factory=None,
) -> Path:
    session_factory = session_factory or SessionLocal

    with _open_csv(output_path) as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=EVENT_JOURNAL_FIELDS,
            delimiter=";",
            extrasaction="ignore",
        )
        writer.writeheader()

        with session_factory() as session:
            rows = session.execute(
                EVENT_LOG_QUERY,
                execution_options={"stream_results": True},
            )
            for row in rows:
                message_age = (
                    row.action_time - row.detection_time
                ).total_seconds() / 60
                elapsed_since_previous = (
                    ""
                    if row.previous_action_time is None
                    else (
                        row.action_time - row.previous_action_time
                    ).total_seconds()
                    / 60
                )
                remaining_relevance = (
                    row.relevance_time - row.action_time
                ).total_seconds() / 60
                writer.writerow(
                    {
                        "event_id": row.event_id,
                        "event_sequence": row.event_sequence,
                        "action_time": _datetime_text(row.action_time),
                        "action_id": row.action_id,
                        "action_name": row.action_name,
                        "message_id": row.message_id,
                        "group_id": row.group_id,
                        "group_name": row.group_name,
                        "group_object_id_start": row.start_object_id,
                        "group_object_id_end": row.end_object_id,
                        "lifetime_distribution_id": (
                            row.lifetime_distribution_id
                        ),
                        "lifetime_distribution_name": (
                            row.lifetime_distribution_name
                        ),
                        "lifetime_mean_minutes": row.lifetime_info_mean,
                        "lifetime_variance": row.lifetime_info_variance,
                        "object_id": row.object_id,
                        "sensor_id": row.sensor_id,
                        "sensor_name": row.sensor_name,
                        "sensor_distribution_id": row.sensor_distribution_id,
                        "sensor_distribution_name": (
                            row.sensor_distribution_name
                        ),
                        "sensor_interval_mean_minutes": (
                            row.sensor_interval_mean
                        ),
                        "sensor_interval_variance": (
                            row.sensor_interval_variance
                        ),
                        "sensor_selection_distribution_id": getattr(
                            row,
                            "sensor_selection_distribution_id",
                            "",
                        ),
                        "sensor_selection_distribution_name": getattr(
                            row,
                            "sensor_selection_distribution_name",
                            "",
                        ),
                        "sensor_selection_mean": getattr(
                            row,
                            "sensor_selection_mean",
                            "",
                        ),
                        "sensor_selection_variance": getattr(
                            row,
                            "sensor_selection_variance",
                            "",
                        ),
                        "trigger_number": row.trigger_number,
                        "detection_time": _datetime_text(row.detection_time),
                        "relevance_time": _datetime_text(row.relevance_time),
                        "node_id": row.node_id,
                        "node_name": row.node_name,
                        "node_type": row.node_type_name,
                        "next_node_id": row.next_node_id,
                        "next_node_name": row.next_node_name,
                        "processing_distribution_id": (
                            row.processing_distribution_id
                        ),
                        "processing_distribution_name": (
                            row.processing_distribution_name
                        ),
                        "processing_time_mean_minutes": (
                            row.processing_time_mean
                        ),
                        "processing_time_variance": (
                            row.processing_time_variance
                        ),
                        "processing_channels": row.channels,
                        "message_age_minutes": f"{message_age:.6f}",
                        "elapsed_since_previous_event_minutes": (
                            ""
                            if elapsed_since_previous == ""
                            else f"{elapsed_since_previous:.6f}"
                        ),
                        "remaining_relevance_minutes": (
                            f"{remaining_relevance:.6f}"
                        ),
                        "is_relevant_at_event": (
                            "1" if row.action_time <= row.relevance_time else "0"
                        ),
                    }
                )

    return output_path
