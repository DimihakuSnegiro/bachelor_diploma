from dataclasses import dataclass
from datetime import datetime, timedelta
import random

import numpy as np

from analytics.detailed_metrics import (
    LatencyMetric,
    create_latency_chart,
    load_latency_metrics,
)
from analytics.information_metrics import (
    CompletenessTimeMetric,
    RelevanceTimeMetric,
    SensorTimeMetric,
    create_completeness_chart,
    create_message_flow_chart,
    create_relevance_chart,
    create_sensor_messages_chart,
    load_completeness_time_metrics,
    load_relevance_time_metrics,
    load_sensor_time_metrics,
)
from analytics.queue_metrics import (
    QueueMetric,
    create_queue_metrics_charts,
    load_queue_metrics,
)
from db.dynamics import reset_dynamics
from db.load_config import load_simulation_config
from gui.configuration_service import ConfigurationService
from simulation.simulation import SimulationEngine, SimulationHistory


@dataclass(frozen=True)
class SimulationRequest:
    start: datetime
    end: datetime
    process_expired_data: bool
    bucket_interval: timedelta
    random_seed: int = 42


@dataclass(frozen=True)
class ReportChart:
    title: str
    figure: object
    description: str = ""


@dataclass(frozen=True)
class SimulationExportData:
    sensor_metrics: tuple[SensorTimeMetric, ...]
    relevance_metrics: tuple[RelevanceTimeMetric, ...]
    completeness_metrics: tuple[CompletenessTimeMetric, ...]
    queue_metrics: tuple[QueueMetric, ...]
    latency_metrics: tuple[LatencyMetric, ...]
    bucket_interval: timedelta
    analysis_end: datetime


@dataclass(frozen=True)
class SimulationResult:
    reports: tuple[ReportChart, ...]
    export_data: SimulationExportData | None = None


def validate_request(request: SimulationRequest) -> None:
    if request.end <= request.start:
        raise ValueError("Время окончания должно быть позже времени начала")
    if request.bucket_interval.total_seconds() <= 0:
        raise ValueError("Интервал аналитики должен быть больше нуля")


def run_simulation(
    request: SimulationRequest,
    configuration_service: ConfigurationService | None = None,
) -> SimulationResult:
    validate_request(request)
    service = configuration_service or ConfigurationService()
    service.validate()

    random.seed(request.random_seed)
    np.random.seed(request.random_seed)
    reset_dynamics()
    config = load_simulation_config(
        start=request.start,
        end=request.end,
        process_expired_data=request.process_expired_data,
    )
    SimulationEngine(config, SimulationHistory()).run_simulation()

    sensor_metrics = load_sensor_time_metrics(
        request.bucket_interval,
        request.start,
        request.end,
    )
    relevance_metrics = load_relevance_time_metrics(
        request.bucket_interval,
        request.start,
        request.end,
    )
    completeness_metrics = load_completeness_time_metrics(
        request.bucket_interval,
        request.start,
        request.end,
    )
    queue_metrics = load_queue_metrics()
    latency_metrics = load_latency_metrics()

    sensor_figure = create_sensor_messages_chart(
        sensor_metrics,
        request.bucket_interval,
    )
    relevance_figure = create_relevance_chart(relevance_metrics)
    completeness_figure = create_completeness_chart(completeness_metrics)
    flow_figure = create_message_flow_chart(relevance_metrics)
    waiting_figure, queue_length_figure = create_queue_metrics_charts(queue_metrics)
    latency_figure = create_latency_chart(latency_metrics)

    return SimulationResult(
        reports=(
            ReportChart(
                "Сообщения",
                sensor_figure,
                "Количество сообщений, сформированных всеми датчиками "
                "в каждом заданном временном интервале.",
            ),
            ReportChart(
                "Актуальность",
                relevance_figure,
                "Накопленные доли своевременно доставленных, утративших "
                "актуальность и ещё находящихся в системе сообщений.",
            ),
            ReportChart(
                "Полнота",
                completeness_figure,
                "Доля наблюдаемых объектов, по которым в ЦПОД имеется "
                "актуальная информация к концу интервала.",
            ),
            ReportChart(
                "Поток сообщений",
                flow_figure,
                "Сравнение числа сформированных, доставленных в ЦПОД "
                "и отброшенных сообщений за каждый интервал.",
            ),
            ReportChart(
                "Время ожидания",
                waiting_figure,
                "Среднее время пребывания сообщения в очереди каждого "
                "пункта обработки.",
            ),
            ReportChart(
                "Длина очереди",
                queue_length_figure,
                "Среднее во времени количество сообщений, ожидающих "
                "обработки в каждом пункте.",
            ),
            ReportChart(
                "Сквозная задержка",
                latency_figure,
                "Средняя и 95-процентильная задержка от обнаружения "
                "объекта датчиком до завершения обработки в ЦПОД.",
            ),
        ),
        export_data=SimulationExportData(
            sensor_metrics=tuple(sensor_metrics),
            relevance_metrics=tuple(relevance_metrics),
            completeness_metrics=tuple(completeness_metrics),
            queue_metrics=tuple(queue_metrics),
            latency_metrics=tuple(latency_metrics),
            bucket_interval=request.bucket_interval,
            analysis_end=request.end,
        ),
    )
