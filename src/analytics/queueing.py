"""Формулы теории массового обслуживания (M/M/c).

Система моделирования — открытая сеть Джексона из станций M/M/c: при
экспоненциальных потоках и обслуживании каждый узел считается независимо
по своему суммарному входному потоку λ.

Обозначения:
    λ  — интенсивность входного потока (заявок/ед.времени);
    μ  — интенсивность обслуживания одного канала (= 1/среднее_время_обработки);
    c  — число каналов;
    a = λ/μ — предложенная нагрузка (Эрланги);
    ρ = a/c — коэффициент загрузки (стабильно при ρ < 1).
"""
import math
from dataclasses import dataclass


@dataclass
class StationMetrics:
    lam: float       # λ — входной поток
    mu: float        # μ — скорость одного канала
    channels: int    # c — число каналов
    a: float         # a = λ/μ — предложенная нагрузка (Эрланги)
    rho: float       # ρ = a/c — загрузка
    p_wait: float    # вероятность ожидания (Эрланг C)
    Lq: float        # среднее число заявок в очереди
    Wq: float        # среднее время ожидания в очереди
    L: float         # среднее число заявок на узле (очередь + обслуживание)
    W: float         # среднее время на узле (ожидание + обслуживание)
    stable: bool     # ρ < 1


def erlang_c(channels: int, a: float) -> float:
    """Вероятность ожидания (формула Эрланга C). a = λ/μ."""
    if channels <= 0:
        raise ValueError("channels must be >= 1")
    rho = a / channels
    if rho >= 1.0:
        return 1.0
    # Σ_{k=0}^{c-1} a^k / k!
    partial = sum(a ** k / math.factorial(k) for k in range(channels))
    last = a ** channels / (math.factorial(channels) * (1.0 - rho))
    return last / (partial + last)


def mmc(channels: int, lam: float, mu: float) -> StationMetrics:
    """Метрики станции M/M/c по входному потоку λ, скорости μ и числу каналов c."""
    if mu <= 0:
        raise ValueError("mu must be > 0")
    a = lam / mu
    rho = a / channels

    if rho >= 1.0:
        # Нестабильно: очередь растёт неограниченно, стационара нет.
        return StationMetrics(lam, mu, channels, a, rho,
                              p_wait=1.0, Lq=math.inf, Wq=math.inf,
                              L=math.inf, W=math.inf, stable=False)

    p_wait = erlang_c(channels, a)
    Lq = p_wait * rho / (1.0 - rho)
    Wq = Lq / lam if lam > 0 else 0.0
    W = Wq + 1.0 / mu
    L = lam * W
    return StationMetrics(lam, mu, channels, a, rho, p_wait, Lq, Wq, L, W, True)
