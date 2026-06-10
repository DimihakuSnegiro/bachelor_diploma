from datetime import timedelta
from math import sqrt

import numpy as np


MAX_SAMPLE_ATTEMPTS = 10_000


def generate_value(
    distribution_id: int,
    expected_value: float,
    variance: float,
) -> float:
    if variance < 0:
        raise ValueError("Variance cannot be negative")

    match distribution_id:
        case 1:
            return float(expected_value)
        case 2:
            half_range = sqrt(3 * variance)
            return float(
                np.random.uniform(
                    expected_value - half_range,
                    expected_value + half_range,
                )
            )
        case 3:
            if expected_value <= 0:
                raise ValueError("Exponential distribution mean must be positive")
            return float(np.random.exponential(expected_value))
        case 4:
            standard_deviation = sqrt(variance)
            return float(np.random.normal(expected_value, standard_deviation))
        case _:
            raise ValueError(
                f"Unknown distribution_id: {distribution_id}"
            )


def generate_time(
    distribution_id: int,
    expected_value: float,
    variance: float,
) -> timedelta:
    if expected_value <= 0:
        raise ValueError("Математическое ожидание времени должно быть больше нуля")
    if variance < 0:
        raise ValueError("Дисперсия времени не может быть отрицательной")

    match distribution_id:
        case 1:
            duration_minutes = expected_value
        case 2:
            half_range = sqrt(3 * variance)
            lower_bound = expected_value - half_range
            if lower_bound <= 0:
                raise ValueError(
                    "Параметры равномерного распределения допускают "
                    "неположительное время"
                )
            duration_minutes = float(
                np.random.uniform(
                    lower_bound,
                    expected_value + half_range,
                )
            )
        case 3:
            duration_minutes = _sample_positive(
                lambda: float(np.random.exponential(expected_value))
            )
        case 4:
            standard_deviation = sqrt(variance)
            duration_minutes = _sample_positive(
                lambda: float(
                    np.random.normal(expected_value, standard_deviation)
                )
            )
        case _:
            raise ValueError(
                f"Неизвестный distribution_id: {distribution_id}"
            )

    return timedelta(minutes=duration_minutes)


def _sample_positive(sample) -> float:
    for _ in range(MAX_SAMPLE_ATTEMPTS):
        value = sample()
        if value > 0:
            return value
    raise ValueError(
        "Не удалось сгенерировать положительную длительность "
        f"за {MAX_SAMPLE_ATTEMPTS} попыток"
    )
