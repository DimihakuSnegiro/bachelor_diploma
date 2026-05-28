from abc import ABC, abstractmethod
from datetime import timedelta

import numpy as np


class Distribution(ABC):
    @abstractmethod
    def sample(self) -> timedelta: ...


class DeterministicDistribution(Distribution):
    def __init__(self, value: float):
        self.value = value

    def sample(self) -> timedelta:
        return timedelta(minutes=self.value)


class UniformDistribution(Distribution):
    def __init__(self, expected_value: float, variance: float):
        self.expected_value = expected_value
        self.variance = variance

    def sample(self) -> timedelta:
        half_range = np.sqrt(3 * self.variance)
        result = float(np.random.uniform(self.expected_value - half_range, self.expected_value + half_range))
        return timedelta(minutes=max(0.0, result))


class ExponentialDistribution(Distribution):
    def __init__(self, mean: float):
        self.mean = mean

    def sample(self) -> timedelta:
        return timedelta(minutes=float(np.random.exponential(self.mean)))


class NormalDistribution(Distribution):
    def __init__(self, expected_value: float, variance: float):
        self.expected_value = expected_value
        self.variance = variance

    def sample(self) -> timedelta:
        result = float(np.random.normal(self.expected_value, np.sqrt(self.variance)))
        return timedelta(minutes=max(0.0, result))
