import os
import csv
from datetime import datetime, timedelta

import pytest
from sqlalchemy import delete, func, select


pytestmark = pytest.mark.postgres


@pytest.mark.skipif(
    os.getenv("RUN_POSTGRES_INTEGRATION") != "1",
    reason="Требуется изолированный тестовый PostgreSQL",
)
def test_full_postgres_simulation_and_crud(tmp_path):
    from analytics.csv_exports import write_event_journal_csv
    from db import models as orm
    from db.database import SessionLocal
    from gui.configuration_service import ConfigurationService
    from gui.simulation_runner import SimulationRequest, run_simulation

    service = ConfigurationService()
    snapshot = service.load_snapshot()
    service.validate()
    central_point = next(
        point for point in snapshot.points if point.next_node_id is None
    )

    group_id = service.add_group(
        name="Интеграционная тестовая группа",
        start_object_id=1001,
        end_object_id=1002,
        distribution_id=1,
        lifetime_mean=10.0,
        lifetime_variance=0.0,
    )
    point_id = service.add_processing_point(
        name="Интеграционный тестовый пункт",
        next_node_id=central_point.point_id,
        distribution_id=1,
        expected_value=0.1,
        variance=0.0,
        channels=1,
    )
    sensor_id = service.add_sensor(
        name="Интеграционный тестовый датчик",
        next_node_id=point_id,
        distribution_id=1,
        intensity=1.0,
        variance=0.0,
        available_group_ids=(group_id,),
        selection_distribution_id=1,
        selection_mean=1.0,
        selection_variance=0.0,
    )

    service.validate()
    created_sensor = next(
        sensor
        for sensor in service.load_snapshot().sensors
        if sensor.sensor_id == sensor_id
    )
    assert created_sensor.available_group_ids == (group_id,)
    assert created_sensor.selection_distribution_id == 1
    assert created_sensor.selection_mean == 1.0
    assert created_sensor.selection_variance == 0.0

    service.delete_node(sensor_id)
    service.delete_node(point_id)
    service.delete_group(group_id)

    start = datetime(2026, 5, 6, 16, 10)
    result = run_simulation(
        SimulationRequest(
            start=start,
            end=start + timedelta(minutes=10),
            process_expired_data=True,
            bucket_interval=timedelta(minutes=2),
        ),
        service,
    )

    assert len(result.reports) == 7
    assert all(report.figure.axes for report in result.reports)
    assert result.export_data is not None

    export_path = write_event_journal_csv(
        output_path=tmp_path / "simulation_event_journal.csv",
    )
    assert export_path.is_file()
    assert export_path.stat().st_size > 0

    with export_path.open(encoding="utf-8-sig", newline="") as stream:
        all_rows = list(csv.DictReader(stream, delimiter=";"))
    assert all_rows
    assert {
        "message_id",
        "group_name",
        "sensor_name",
        "node_name",
        "action_name",
        "action_time",
    }.issubset(all_rows[0])
    assert [row["action_time"] for row in all_rows] == sorted(
        row["action_time"] for row in all_rows
    )

    with SessionLocal() as session:
        messages_count = session.scalar(
            select(func.count()).select_from(orm.Message)
        )
        events_count = session.scalar(
            select(func.count()).select_from(orm.MessageEvent)
        )
        detected_groups = session.execute(
            select(orm.Message.sensor_id, orm.Message.group_id).distinct()
        ).all()

    assert messages_count > 0
    assert events_count > messages_count
    available_groups_by_sensor = {
        sensor.sensor_id: set(sensor.available_group_ids)
        for sensor in snapshot.sensors
    }
    assert all(
        group_id in available_groups_by_sensor[sensor_id]
        for sensor_id, group_id in detected_groups
    )

    sensor = snapshot.sensors[0]
    group = snapshot.groups[0]
    manual_message_id = 9_000_000_000
    with SessionLocal.begin() as session:
        session.add(
            orm.Message(
                message_id=manual_message_id,
                group_id=group.group_id,
                object_id=group.start_object_id,
                sensor_id=sensor.sensor_id,
                trigger_number=9_000_000,
                detection_time=start,
                relevance_time=start + timedelta(seconds=30),
            )
        )
        session.add(
            orm.MessageEvent(
                message_id=manual_message_id,
                node_id=sensor.next_node_id,
                action_id=5,
                action_time=start + timedelta(minutes=1),
            )
        )

    from analytics.information_metrics import load_relevance_time_metrics

    dropped_metrics = load_relevance_time_metrics(timedelta(minutes=2))
    assert any(metric.dropped_in_bucket == 1 for metric in dropped_metrics)
    assert dropped_metrics[-1].dropped_messages == 1

    with SessionLocal.begin() as session:
        session.execute(
            delete(orm.Message).where(orm.Message.message_id == manual_message_id)
        )
