"""Тесты формул ТМО на эталонных значениях M/M/1 и M/M/c.

Запуск:  python -m pytest tests/test_queueing.py -q
"""
import math

import pytest

from analytics.queueing import erlang_c, mmc


def test_mm1_known_values():
    # M/M/1: λ=0.5, μ=1 → ρ=0.5. Эталон: P_wait=0.5, Lq=0.5, Wq=1, W=2, L=1.
    m = mmc(channels=1, lam=0.5, mu=1.0)
    assert m.stable
    assert m.rho == pytest.approx(0.5)
    assert m.p_wait == pytest.approx(0.5)        # для M/M/1 P_wait = ρ
    assert m.Lq == pytest.approx(0.5)
    assert m.Wq == pytest.approx(1.0)
    assert m.W == pytest.approx(2.0)
    assert m.L == pytest.approx(1.0)


def test_mm2_known_values():
    # M/M/2: λ=1, μ=1, c=2 → a=1, ρ=0.5. Эталон Эрланг C: P_wait=1/3, Lq=1/3.
    m = mmc(channels=2, lam=1.0, mu=1.0)
    assert m.stable
    assert m.a == pytest.approx(1.0)
    assert m.rho == pytest.approx(0.5)
    assert m.p_wait == pytest.approx(1.0 / 3.0)
    assert m.Lq == pytest.approx(1.0 / 3.0)
    assert m.Wq == pytest.approx(1.0 / 3.0)
    assert m.W == pytest.approx(1.0 / 3.0 + 1.0)


def test_erlang_c_matches_mm1():
    # Для одного канала Эрланг C совпадает с ρ.
    assert erlang_c(1, 0.7) == pytest.approx(0.7)


def test_unstable_when_rho_ge_1():
    m = mmc(channels=1, lam=2.0, mu=1.0)   # ρ=2
    assert not m.stable
    assert m.rho == pytest.approx(2.0)
    assert math.isinf(m.Lq) and math.isinf(m.Wq) and math.isinf(m.W)


def test_zero_arrival_is_idle():
    m = mmc(channels=1, lam=0.0, mu=1.0)
    assert m.stable
    assert m.rho == 0.0
    assert m.Lq == 0.0
    assert m.Wq == 0.0
    assert m.W == pytest.approx(1.0)           # только обслуживание


def test_more_channels_reduce_waiting():
    # При той же нагрузке больше каналов -> меньше ожидание.
    one = mmc(channels=1, lam=0.9, mu=1.0)
    two = mmc(channels=2, lam=0.9, mu=1.0)
    assert two.Wq < one.Wq
