import os
from datetime import datetime
from datetime import timedelta

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from matplotlib.figure import Figure
from PySide6.QtWidgets import QApplication

from gui import app as app_module
from gui.app import MainWindow, ResultsWindow
from gui.configuration_service import (
    ConfigurationSnapshot,
    DistributionRecord,
    GroupRecord,
    ProcessingPointRecord,
    SensorRecord,
)
from gui.simulation_runner import (
    ReportChart,
    SimulationExportData,
    SimulationResult,
)


def sample_snapshot():
    return ConfigurationSnapshot(
        distributions=(DistributionRecord(1, "Детерминированное"),),
        sensors=(
            SensorRecord(
                1,
                "Датчик",
                10,
                "ЦПОД",
                1,
                "Детерминированное",
                5.0,
                0.0,
                selection_distribution_id=1,
                selection_distribution_name="Детерминированное",
                selection_mean=1.0,
                selection_variance=0.0,
                available_group_ids=(1,),
            ),
        ),
        points=(
            ProcessingPointRecord(
                10,
                "ЦПОД",
                None,
                None,
                1,
                "Детерминированное",
                1.0,
                0.0,
                2,
            ),
        ),
        groups=(
            GroupRecord(
                1,
                "Группа",
                1,
                10,
                1,
                "Детерминированное",
                10.0,
                0.0,
            ),
        ),
    )


class FakeService:
    def load_snapshot(self):
        return sample_snapshot()


def application():
    return QApplication.instance() or QApplication([])


def test_main_window_loads_configuration_and_builds_request():
    application()
    window = MainWindow(FakeService())
    window.analytics_interval.setText("30m")

    request = window.build_simulation_request()

    assert window.tabs.count() == 4
    assert window.sensor_table.rowCount() == 1
    assert window.sensor_table.item(0, 6).text() == "1"
    assert window.point_table.rowCount() == 1
    assert window.group_table.rowCount() == 1
    assert request.bucket_interval == timedelta(minutes=30)
    assert request.random_seed == 42
    assert request.end > request.start
    window.close()


def test_group_id_parser_preserves_sensor_group_order():
    assert MainWindow._parse_group_ids("3, 1, 7") == (3, 1, 7)
    assert MainWindow._parse_group_ids("  ") is None


def test_results_window_creates_tab_for_each_report(tmp_path):
    application()
    result = SimulationResult(
        reports=(
            ReportChart("Первый", Figure()),
            ReportChart("Второй", Figure()),
        )
    )

    window = ResultsWindow(result)

    assert window.centralWidget().count() == 2
    assert window.centralWidget().tabText(0) == "Первый"
    assert not window.export_action.isEnabled()
    window.close()


def test_results_window_exports_csv_files(monkeypatch, tmp_path):
    application()
    destination = tmp_path / "export"
    export_data = SimulationExportData(
        sensor_metrics=(),
        relevance_metrics=(),
        completeness_metrics=(),
        queue_metrics=(),
        latency_metrics=(),
        bucket_interval=timedelta(minutes=15),
        analysis_end=datetime(2026, 5, 6, 12),
    )
    result = SimulationResult(
        reports=(),
        export_data=export_data,
    )
    monkeypatch.setattr(
        app_module.QFileDialog,
        "getSaveFileName",
        lambda *args: (str(destination / "events.csv"), "CSV-файлы (*.csv)"),
    )
    monkeypatch.setattr(
        app_module.QMessageBox,
        "information",
        lambda *args: None,
    )
    calls = []
    monkeypatch.setattr(
        app_module,
        "write_event_journal_csv",
        lambda **kwargs: calls.append(kwargs) or kwargs["output_path"],
    )
    window = ResultsWindow(result)

    window.export_csv()

    assert window.export_action.isEnabled()
    assert calls[0]["output_path"] == destination / "events.csv"
    window.close()


def test_simulation_finishes_and_opens_results_window(tmp_path):
    app = application()
    result = SimulationResult(
        reports=(ReportChart("График", Figure()),)
    )
    window = MainWindow(
        FakeService(),
        simulation_runner=lambda request: result,
    )

    window.start_simulation()
    assert window.worker.wait(5000)
    app.processEvents()

    assert window.run_button.isEnabled()
    assert len(window.result_windows) == 1
    assert window.result_windows[0].isVisible()
    window.result_windows[0].close()
    window.close()


def test_starting_new_simulation_disables_old_result_export():
    app = application()
    export_data = SimulationExportData(
        sensor_metrics=(),
        relevance_metrics=(),
        completeness_metrics=(),
        queue_metrics=(),
        latency_metrics=(),
        bucket_interval=timedelta(minutes=15),
        analysis_end=datetime(2026, 5, 6, 12),
    )
    result = SimulationResult(reports=(), export_data=export_data)
    window = MainWindow(
        FakeService(),
        simulation_runner=lambda request: result,
    )
    old_results = ResultsWindow(result, window)
    window.result_windows.append(old_results)

    assert old_results.export_action.isEnabled()
    window.start_simulation()
    assert window.worker.wait(5000)
    app.processEvents()

    assert not old_results.export_action.isEnabled()
    old_results.close()
    window.result_windows[-1].close()
    window.close()
