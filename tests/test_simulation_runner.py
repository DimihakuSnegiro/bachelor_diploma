from datetime import datetime, timedelta
import pytest

from gui import simulation_runner
from gui.simulation_runner import SimulationRequest


def make_request():
    return SimulationRequest(
        start=datetime(2026, 5, 6, 10),
        end=datetime(2026, 5, 6, 12),
        process_expired_data=True,
        bucket_interval=timedelta(minutes=15),
    )


def test_validate_request_rejects_invalid_period():
    request = make_request()
    with pytest.raises(ValueError):
        simulation_runner.validate_request(
            SimulationRequest(
                start=request.end,
                end=request.start,
                process_expired_data=True,
                bucket_interval=request.bucket_interval,
            )
        )


def test_run_simulation_builds_all_reports_without_writing_files(monkeypatch):
    calls = []

    class FakeService:
        def validate(self):
            calls.append("validate")

    class FakeHistory:
        pass

    class FakeEngine:
        def __init__(self, config, history):
            assert config == "config"
            assert isinstance(history, FakeHistory)

        def run_simulation(self):
            calls.append("run")

    monkeypatch.setattr(simulation_runner, "reset_dynamics", lambda: calls.append("reset"))
    monkeypatch.setattr(
        simulation_runner.random,
        "seed",
        lambda value: calls.append(("random_seed", value)),
    )
    monkeypatch.setattr(
        simulation_runner.np.random,
        "seed",
        lambda value: calls.append(("numpy_seed", value)),
    )
    monkeypatch.setattr(
        simulation_runner,
        "load_simulation_config",
        lambda **kwargs: "config",
    )
    monkeypatch.setattr(simulation_runner, "SimulationHistory", FakeHistory)
    monkeypatch.setattr(simulation_runner, "SimulationEngine", FakeEngine)
    monkeypatch.setattr(
        simulation_runner,
        "load_sensor_time_metrics",
        lambda interval, start, end: ["sensor"],
    )
    monkeypatch.setattr(
        simulation_runner,
        "load_relevance_time_metrics",
        lambda interval, start, end: ["relevance"],
    )
    monkeypatch.setattr(
        simulation_runner,
        "load_completeness_time_metrics",
        lambda interval, start, end: ["completeness"],
    )
    monkeypatch.setattr(simulation_runner, "load_queue_metrics", lambda: ["queue"])
    monkeypatch.setattr(
        simulation_runner,
        "load_latency_metrics",
        lambda: ["latency"],
    )

    figures = [object() for _ in range(7)]
    monkeypatch.setattr(
        simulation_runner,
        "create_sensor_messages_chart",
        lambda metrics, bucket_interval: figures[0],
    )
    monkeypatch.setattr(
        simulation_runner,
        "create_relevance_chart",
        lambda metrics: figures[1],
    )
    monkeypatch.setattr(
        simulation_runner,
        "create_completeness_chart",
        lambda metrics: figures[2],
    )
    monkeypatch.setattr(
        simulation_runner,
        "create_message_flow_chart",
        lambda metrics: figures[3],
    )
    monkeypatch.setattr(
        simulation_runner,
        "create_queue_metrics_charts",
        lambda metrics: (figures[4], figures[5]),
    )
    monkeypatch.setattr(
        simulation_runner,
        "create_latency_chart",
        lambda metrics: figures[6],
    )

    result = simulation_runner.run_simulation(make_request(), FakeService())

    assert calls == [
        "validate",
        ("random_seed", 42),
        ("numpy_seed", 42),
        "reset",
        "run",
    ]
    assert [report.figure for report in result.reports] == figures
    assert len(result.reports) == 7
    assert result.export_data is not None
    assert result.export_data.sensor_metrics == ("sensor",)
    assert result.export_data.analysis_end == make_request().end


def test_invalid_configuration_does_not_clear_results(monkeypatch):
    calls = []

    class InvalidService:
        def validate(self):
            raise ValueError("invalid graph")

    monkeypatch.setattr(
        simulation_runner,
        "reset_dynamics",
        lambda: calls.append("reset"),
    )

    with pytest.raises(ValueError, match="invalid graph"):
        simulation_runner.run_simulation(make_request(), InvalidService())

    assert calls == []
