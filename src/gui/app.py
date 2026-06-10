import sys
from argparse import ArgumentTypeError
from collections.abc import Callable
from pathlib import Path

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.backends.backend_qtagg import NavigationToolbar2QT
from PySide6.QtCore import QDateTime, QThread, Qt, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QDateTimeEdit,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from analytics.information_metrics import parse_bucket_interval
from analytics.csv_exports import write_event_journal_csv
from gui.configuration_service import (
    ConfigurationError,
    ConfigurationService,
    ConfigurationSnapshot,
)
from gui.simulation_runner import (
    SimulationRequest,
    SimulationResult,
    run_simulation,
)


class SimulationThread(QThread):
    completed = Signal(object)
    failed = Signal(str)

    def __init__(
        self,
        request: SimulationRequest,
        runner: Callable[[SimulationRequest], SimulationResult],
        parent=None,
    ):
        super().__init__(parent)
        self.request = request
        self.runner = runner

    def run(self) -> None:
        try:
            self.completed.emit(self.runner(self.request))
        except Exception as error:
            self.failed.emit(str(error))


class ResultsWindow(QMainWindow):
    def __init__(self, result: SimulationResult, parent=None):
        super().__init__(parent)
        self.result = result
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle("Результаты моделирования")
        self.resize(1200, 800)

        toolbar = self.addToolBar("Экспорт")
        self.export_action = QAction("Сохранить единый CSV...", self)
        self.export_action.setEnabled(result.export_data is not None)
        self.export_action.triggered.connect(self.export_csv)
        toolbar.addAction(self.export_action)

        tabs = QTabWidget()
        self.report_tabs = tabs
        for report in result.reports:
            index = tabs.addTab(
                self._chart_page(report.figure, report.description),
                report.title,
            )
            tabs.setTabToolTip(index, report.description)
        self.setCentralWidget(tabs)

    def export_csv(self) -> None:
        filename, _ = QFileDialog.getSaveFileName(
            self,
            "Сохранить журнал событий моделирования",
            "simulation_event_journal.csv",
            "CSV-файлы (*.csv)",
        )
        if not filename:
            return
        output_path = Path(filename)
        if output_path.suffix.lower() != ".csv":
            output_path = output_path.with_suffix(".csv")
        export_data = self.result.export_data
        if export_data is None:
            return
        try:
            saved_path = write_event_journal_csv(output_path=output_path)
        except Exception as error:
            QMessageBox.critical(
                self,
                "Не удалось выгрузить CSV",
                str(error),
            )
            return
        QMessageBox.information(
            self,
            "CSV сохранён",
            f"Журнал событий моделирования сохранён:\n{saved_path}",
        )

    @staticmethod
    def _chart_page(figure, description: str = "") -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        if description:
            description_label = QLabel(description)
            description_label.setWordWrap(True)
            description_label.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse
            )
            layout.addWidget(description_label)
        canvas = FigureCanvasQTAgg(figure)
        layout.addWidget(NavigationToolbar2QT(canvas, page))
        layout.addWidget(canvas)
        return page


class MainWindow(QMainWindow):
    def __init__(
        self,
        configuration_service: ConfigurationService | None = None,
        simulation_runner: Callable[[SimulationRequest], SimulationResult] = run_simulation,
    ):
        super().__init__()
        self.configuration_service = (
            configuration_service or ConfigurationService()
        )
        self.simulation_runner = simulation_runner
        self.snapshot: ConfigurationSnapshot | None = None
        self.worker: SimulationThread | None = None
        self.result_windows: list[ResultsWindow] = []

        self.setWindowTitle("Имитационная модель информационного обеспечения")
        self.resize(1180, 760)
        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)

        self._build_sensor_tab()
        self._build_point_tab()
        self._build_group_tab()
        self._build_simulation_tab()
        self.refresh_configuration(show_dialog=False)

    def _build_sensor_tab(self) -> None:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.sensor_table = self._create_table(
            [
                "ID",
                "Название",
                "Следующий пункт",
                "Распределение интервала",
                "Интервал",
                "Дисперсия интервала",
                "Группы (по порядку)",
                "Rsel",
                "Msel",
                "Vsel",
            ]
        )
        layout.addWidget(self.sensor_table)

        form_box = QGroupBox("Новый датчик")
        form = QFormLayout(form_box)
        self.sensor_name = QLineEdit()
        self.sensor_next = QComboBox()
        self.sensor_distribution = QComboBox()
        self.sensor_intensity = self._double_spin(0.001, 1_000_000, 2.5)
        self.sensor_variance = self._double_spin(0, 1_000_000, 1.0)
        self.sensor_groups = QLineEdit()
        self.sensor_groups.setPlaceholderText(
            "Например: 3, 1, 7; пусто = все группы"
        )
        self.sensor_selection_distribution = QComboBox()
        self.sensor_selection_mean = self._double_spin(
            -1_000_000,
            1_000_000,
            1.0,
        )
        self.sensor_selection_variance = self._double_spin(
            0,
            1_000_000,
            0.0,
        )
        form.addRow("Название", self.sensor_name)
        form.addRow("Первый пункт обработки", self.sensor_next)
        form.addRow("Распределение интервала", self.sensor_distribution)
        form.addRow("Средний интервал, мин", self.sensor_intensity)
        form.addRow("Дисперсия интервала", self.sensor_variance)
        form.addRow("Доступные группы Π_i", self.sensor_groups)
        form.addRow(
            "Распределение селективности Rsel",
            self.sensor_selection_distribution,
        )
        form.addRow("Центр селективности Msel", self.sensor_selection_mean)
        form.addRow(
            "Дисперсия селективности Vsel",
            self.sensor_selection_variance,
        )
        layout.addWidget(form_box)

        buttons = QHBoxLayout()
        add_button = QPushButton("Добавить датчик")
        delete_button = QPushButton("Удалить выбранный")
        add_button.clicked.connect(self.add_sensor)
        delete_button.clicked.connect(
            lambda: self.delete_selected_node(self.sensor_table)
        )
        buttons.addWidget(add_button)
        buttons.addWidget(delete_button)
        buttons.addStretch()
        layout.addLayout(buttons)
        self.tabs.addTab(page, "Датчики")

    def _build_point_tab(self) -> None:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.point_table = self._create_table(
            ["ID", "Название", "Следующий пункт", "Распределение", "Обработка", "Дисперсия", "Каналы"]
        )
        layout.addWidget(self.point_table)

        form_box = QGroupBox("Новый пункт обработки")
        form = QFormLayout(form_box)
        self.point_name = QLineEdit()
        self.point_next = QComboBox()
        self.point_distribution = QComboBox()
        self.point_expected = self._double_spin(0.001, 1_000_000, 1.0)
        self.point_variance = self._double_spin(0, 1_000_000, 1.0)
        self.point_channels = QSpinBox()
        self.point_channels.setRange(1, 10_000)
        form.addRow("Название", self.point_name)
        form.addRow("Следующий пункт", self.point_next)
        form.addRow("Распределение", self.point_distribution)
        form.addRow("Среднее время, мин", self.point_expected)
        form.addRow("Дисперсия", self.point_variance)
        form.addRow("Количество каналов", self.point_channels)
        layout.addWidget(form_box)

        buttons = QHBoxLayout()
        add_button = QPushButton("Добавить пункт")
        delete_button = QPushButton("Удалить выбранный")
        add_button.clicked.connect(self.add_processing_point)
        delete_button.clicked.connect(
            lambda: self.delete_selected_node(self.point_table)
        )
        buttons.addWidget(add_button)
        buttons.addWidget(delete_button)
        buttons.addStretch()
        layout.addLayout(buttons)
        self.tabs.addTab(page, "Пункты обработки")

    def _build_group_tab(self) -> None:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.group_table = self._create_table(
            ["ID", "Название", "Первый объект", "Последний объект", "Распределение", "Срок", "Дисперсия"]
        )
        layout.addWidget(self.group_table)

        form_box = QGroupBox("Новая группа объектов")
        form = QFormLayout(form_box)
        self.group_name = QLineEdit()
        self.group_start = QSpinBox()
        self.group_end = QSpinBox()
        self.group_start.setRange(-1_000_000_000, 1_000_000_000)
        self.group_end.setRange(-1_000_000_000, 1_000_000_000)
        self.group_start.setValue(1)
        self.group_end.setValue(10)
        self.group_distribution = QComboBox()
        self.group_lifetime = self._double_spin(0.001, 1_000_000, 10.0)
        self.group_variance = self._double_spin(0, 1_000_000, 0)
        form.addRow("Название", self.group_name)
        form.addRow("Первый ID объекта", self.group_start)
        form.addRow("Последний ID объекта", self.group_end)
        form.addRow("Распределение", self.group_distribution)
        form.addRow("Средний срок, мин", self.group_lifetime)
        form.addRow("Дисперсия", self.group_variance)
        layout.addWidget(form_box)

        buttons = QHBoxLayout()
        add_button = QPushButton("Добавить группу")
        delete_button = QPushButton("Удалить выбранную")
        add_button.clicked.connect(self.add_group)
        delete_button.clicked.connect(self.delete_selected_group)
        buttons.addWidget(add_button)
        buttons.addWidget(delete_button)
        buttons.addStretch()
        layout.addLayout(buttons)
        self.tabs.addTab(page, "Группы объектов")

    def _build_simulation_tab(self) -> None:
        page = QWidget()
        layout = QVBoxLayout(page)
        settings_box = QGroupBox("Параметры моделирования")
        form = QFormLayout(settings_box)
        self.start_time = QDateTimeEdit(QDateTime.currentDateTime())
        self.end_time = QDateTimeEdit(QDateTime.currentDateTime().addDays(1))
        self.start_time.setCalendarPopup(True)
        self.end_time.setCalendarPopup(True)
        self.start_time.setDisplayFormat("dd.MM.yyyy HH:mm:ss")
        self.end_time.setDisplayFormat("dd.MM.yyyy HH:mm:ss")
        self.process_expired = QCheckBox("Продолжать обработку неактуальных сообщений")
        self.process_expired.setChecked(True)
        self.analytics_interval = QLineEdit("1h")
        self.analytics_interval.setPlaceholderText("Например: 15m, 1h30m, 2h")
        self.random_seed = QSpinBox()
        self.random_seed.setRange(0, 2_147_483_647)
        self.random_seed.setValue(42)
        form.addRow("Начало", self.start_time)
        form.addRow("Окончание", self.end_time)
        form.addRow("", self.process_expired)
        form.addRow("Интервал аналитики", self.analytics_interval)
        form.addRow("Seed генератора", self.random_seed)
        layout.addWidget(settings_box)

        self.run_button = QPushButton("Запустить моделирование")
        self.run_button.setMinimumHeight(44)
        self.run_button.clicked.connect(self.start_simulation)
        layout.addWidget(self.run_button)

        self.progress = QProgressBar()
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        layout.addWidget(self.progress)

        self.simulation_status = QLabel(
            "Перед запуском структура системы будет автоматически проверена. "
            "После завершения откроется окно с графиками."
        )
        self.simulation_status.setWordWrap(True)
        layout.addWidget(self.simulation_status)

        clear_button = QPushButton("Очистить результаты предыдущего прогона")
        clear_button.clicked.connect(self.clear_results)
        layout.addWidget(clear_button)
        layout.addStretch()
        self.tabs.addTab(page, "Моделирование")

    @staticmethod
    def _create_table(headers: list[str]) -> QTableWidget:
        table = QTableWidget(0, len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        return table

    @staticmethod
    def _double_spin(minimum: float, maximum: float, value: float) -> QDoubleSpinBox:
        spin = QDoubleSpinBox()
        spin.setDecimals(3)
        spin.setRange(minimum, maximum)
        spin.setValue(value)
        return spin

    def refresh_configuration(self, show_dialog: bool = True) -> None:
        try:
            self.snapshot = self.configuration_service.load_snapshot()
            self._fill_tables(self.snapshot)
            self._fill_combos(self.snapshot)
            self.statusBar().showMessage("Конфигурация загружена", 3000)
        except Exception as error:
            self.statusBar().showMessage(f"Ошибка БД: {error}")
            if show_dialog:
                self._show_error("Не удалось загрузить конфигурацию", error)

    def _fill_tables(self, snapshot: ConfigurationSnapshot) -> None:
        self._set_rows(
            self.sensor_table,
            [
                (
                    sensor.sensor_id,
                    sensor.name,
                    sensor.next_node_name or "Не задан",
                    sensor.distribution_name,
                    sensor.intensity,
                    sensor.variance,
                    ", ".join(map(str, sensor.available_group_ids)),
                    sensor.selection_distribution_name,
                    sensor.selection_mean,
                    sensor.selection_variance,
                )
                for sensor in snapshot.sensors
            ],
        )
        self._set_rows(
            self.point_table,
            [
                (
                    point.point_id,
                    point.name,
                    point.next_node_name or "Центральный",
                    point.distribution_name,
                    point.expected_value,
                    point.variance,
                    point.channels,
                )
                for point in snapshot.points
            ],
        )
        self._set_rows(
            self.group_table,
            [
                (
                    group.group_id,
                    group.name,
                    group.start_object_id,
                    group.end_object_id,
                    group.distribution_name,
                    group.lifetime_mean,
                    group.lifetime_variance,
                )
                for group in snapshot.groups
            ],
        )

    @staticmethod
    def _set_rows(table: QTableWidget, rows: list[tuple]) -> None:
        table.setRowCount(len(rows))
        for row_index, row in enumerate(rows):
            for column_index, value in enumerate(row):
                table.setItem(
                    row_index,
                    column_index,
                    QTableWidgetItem(str(value)),
                )

    def _fill_combos(self, snapshot: ConfigurationSnapshot) -> None:
        distributions = [
            (distribution.name, distribution.distribution_id)
            for distribution in snapshot.distributions
        ]
        points = [
            (f"{point.point_id}: {point.name}", point.point_id)
            for point in snapshot.points
        ]
        self._set_combo(self.sensor_distribution, distributions)
        self._set_combo(
            self.sensor_selection_distribution,
            distributions,
        )
        self._set_combo(self.point_distribution, distributions)
        self._set_combo(self.group_distribution, distributions)
        self._set_combo(self.sensor_next, points)
        self._set_combo(
            self.point_next,
            [("Центральный пункт (без следующего узла)", None), *points],
        )

    @staticmethod
    def _set_combo(combo: QComboBox, values: list[tuple[str, object]]) -> None:
        current_data = combo.currentData()
        combo.clear()
        for label, data in values:
            combo.addItem(label, data)
        index = combo.findData(current_data)
        if index >= 0:
            combo.setCurrentIndex(index)

    def add_sensor(self) -> None:
        self._perform_configuration_action(
            lambda: self.configuration_service.add_sensor(
                name=self.sensor_name.text(),
                next_node_id=self._required_combo_value(
                    self.sensor_next, "Добавьте пункт обработки"
                ),
                distribution_id=self._required_combo_value(
                    self.sensor_distribution, "В БД нет распределений"
                ),
                intensity=self.sensor_intensity.value(),
                variance=self.sensor_variance.value(),
                available_group_ids=self._parse_group_ids(
                    self.sensor_groups.text()
                ),
                selection_distribution_id=self._required_combo_value(
                    self.sensor_selection_distribution,
                    "В БД нет распределений",
                ),
                selection_mean=self.sensor_selection_mean.value(),
                selection_variance=self.sensor_selection_variance.value(),
            ),
            self.sensor_name,
        )

    def add_processing_point(self) -> None:
        self._perform_configuration_action(
            lambda: self.configuration_service.add_processing_point(
                name=self.point_name.text(),
                next_node_id=self.point_next.currentData(),
                distribution_id=self._required_combo_value(
                    self.point_distribution, "В БД нет распределений"
                ),
                expected_value=self.point_expected.value(),
                variance=self.point_variance.value(),
                channels=self.point_channels.value(),
            ),
            self.point_name,
        )

    def add_group(self) -> None:
        self._perform_configuration_action(
            lambda: self.configuration_service.add_group(
                name=self.group_name.text(),
                start_object_id=self.group_start.value(),
                end_object_id=self.group_end.value(),
                distribution_id=self._required_combo_value(
                    self.group_distribution, "В БД нет распределений"
                ),
                lifetime_mean=self.group_lifetime.value(),
                lifetime_variance=self.group_variance.value(),
            ),
            self.group_name,
        )

    @staticmethod
    def _required_combo_value(combo: QComboBox, message: str):
        value = combo.currentData()
        if value is None:
            raise ConfigurationError(message)
        return value

    @staticmethod
    def _parse_group_ids(value: str) -> tuple[int, ...] | None:
        text = value.strip()
        if not text:
            return None
        parts = [part.strip() for part in text.split(",")]
        if any(not part for part in parts):
            raise ConfigurationError(
                "Список групп должен содержать ID через запятую"
            )
        try:
            return tuple(int(part) for part in parts)
        except ValueError as error:
            raise ConfigurationError(
                "ID групп должны быть целыми числами"
            ) from error

    def _perform_configuration_action(
        self,
        action: Callable[[], object],
        name_field: QLineEdit,
    ) -> None:
        try:
            action()
            name_field.clear()
            self.refresh_configuration()
        except Exception as error:
            self._show_error("Не удалось изменить конфигурацию", error)

    def delete_selected_node(self, table: QTableWidget) -> None:
        node_id = self._selected_id(table)
        if node_id is None:
            QMessageBox.information(self, "Удаление", "Выберите строку в таблице")
            return
        if not self._confirm_delete():
            return
        try:
            self.configuration_service.delete_node(node_id)
            self.refresh_configuration()
        except Exception as error:
            self._show_error("Не удалось удалить узел", error)

    def delete_selected_group(self) -> None:
        group_id = self._selected_id(self.group_table)
        if group_id is None:
            QMessageBox.information(self, "Удаление", "Выберите строку в таблице")
            return
        if not self._confirm_delete():
            return
        try:
            self.configuration_service.delete_group(group_id)
            self.refresh_configuration()
        except Exception as error:
            self._show_error("Не удалось удалить группу", error)

    @staticmethod
    def _selected_id(table: QTableWidget) -> int | None:
        row = table.currentRow()
        if row < 0 or table.item(row, 0) is None:
            return None
        return int(table.item(row, 0).text())

    def _confirm_delete(self) -> bool:
        answer = QMessageBox.question(
            self,
            "Подтверждение",
            "Удалить выбранную запись? Входящие связи с узлом будут сброшены.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes

    def clear_results(self) -> None:
        answer = QMessageBox.question(
            self,
            "Очистка результатов",
            "Удалить сообщения и события предыдущего прогона?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self.configuration_service.clear_results()
            self.statusBar().showMessage("Результаты очищены", 3000)
        except Exception as error:
            self._show_error("Не удалось очистить результаты", error)

    def build_simulation_request(self) -> SimulationRequest:
        try:
            interval = parse_bucket_interval(self.analytics_interval.text())
        except ArgumentTypeError as error:
            raise ValueError(str(error)) from error
        return SimulationRequest(
            start=self.start_time.dateTime().toPython(),
            end=self.end_time.dateTime().toPython(),
            process_expired_data=self.process_expired.isChecked(),
            bucket_interval=interval,
            random_seed=self.random_seed.value(),
        )

    def start_simulation(self) -> None:
        if self.worker is not None and self.worker.isRunning():
            return
        try:
            request = self.build_simulation_request()
        except Exception as error:
            self._show_error("Проверьте параметры моделирования", error)
            return

        for window in self.result_windows:
            window.export_action.setEnabled(False)
            window.export_action.setToolTip(
                "Экспорт недоступен: запущено новое моделирование"
            )
        self.run_button.setEnabled(False)
        self.progress.setRange(0, 0)
        self.simulation_status.setText("Моделирование выполняется...")
        self.worker = SimulationThread(request, self.simulation_runner, self)
        self.worker.completed.connect(self._simulation_completed)
        self.worker.failed.connect(self._simulation_failed)
        self.worker.finished.connect(self._simulation_finished)
        self.worker.start()

    def _simulation_completed(self, result: SimulationResult) -> None:
        self.simulation_status.setText("Моделирование успешно завершено")
        window = ResultsWindow(result, self)
        self.result_windows.append(window)
        window.show()

    def _simulation_failed(self, details: str) -> None:
        self.simulation_status.setText("Моделирование завершилось с ошибкой")
        QMessageBox.critical(
            self,
            "Ошибка моделирования",
            details or "Неизвестная ошибка",
        )

    def _simulation_finished(self) -> None:
        self.run_button.setEnabled(True)
        self.progress.setRange(0, 1)
        self.progress.setValue(1)

    def _show_error(self, title: str, error: Exception) -> None:
        QMessageBox.critical(self, title, str(error))


def run_app() -> int:
    application = QApplication.instance() or QApplication(sys.argv)
    application.setStyle("Fusion")
    window = MainWindow()
    window.show()
    return application.exec()
