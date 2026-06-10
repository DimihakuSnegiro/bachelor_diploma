"""Аналитика системы по теории массового обслуживания + графики.

Читает конфигурацию из БД, считает поток λ по топологии (next_node),
по каждому пункту обработки — метрики M/M/c, сквозные задержки по датчикам,
и сравнивает с измеренными значениями последнего прогона (если он есть).
Графики сохраняются в artifacts/analytics/.

Запуск из корня проекта:
    python -m analytics.analyze
"""
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Dict

import matplotlib
matplotlib.use("Agg")  # без окна — сохраняем в файлы
import matplotlib.pyplot as plt
import numpy as np
from sqlalchemy import text

from analytics.queueing import mmc, StationMetrics
from db.database import SessionLocal
from db.load_config import load_simulation_config

PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = PROJECT_ROOT / "artifacts" / "analytics"


def arrival_rates(config) -> Dict[int, float]:
    """λ на каждый пункт обработки: суммируем интенсивности датчиков по пути."""
    lam: Dict[int, float] = defaultdict(float)
    for sensor_id, sensor in config.sensors.items():
        rate = 1.0 / sensor.expected_value          # intensity = средний интервал
        node = config.next_node.get(sensor_id)
        while node is not None:
            if node in config.points:
                lam[node] += rate
            node = config.next_node.get(node)
    return lam


def path_points(config, sensor_id):
    """Список пунктов обработки на пути датчика (по топологии)."""
    points = []
    node = config.next_node.get(sensor_id)
    while node is not None:
        if node in config.points:
            points.append(node)
        node = config.next_node.get(node)
    return points


def node_names(session) -> Dict[int, str]:
    return dict(session.execute(text("SELECT node_id, node_name FROM nodes")).all())


def measured_metrics(session):
    """Из прогона: окно, загрузка и Wq по узлам. Пусто, если динамики нет."""
    total = session.execute(text("SELECT count(*) FROM message_events")).scalar()
    if not total:
        return None

    window_sec = session.execute(text(
        "SELECT EXTRACT(EPOCH FROM (MAX(action_time) - MIN(action_time))) FROM message_events"
    )).scalar() or 0.0

    busy = dict(session.execute(text("""
        SELECT s.node_id, SUM(EXTRACT(EPOCH FROM (e.action_time - s.action_time))) AS busy_sec
        FROM message_events s
        JOIN message_events e
          ON e.message_id = s.message_id AND e.node_id = s.node_id AND e.action_id = 4
        WHERE s.action_id = 3
        GROUP BY s.node_id
    """)).all())

    wq = dict(session.execute(text("""
        SELECT node_id, AVG(wait_sec) / 60.0 AS wq_min FROM (
            SELECT me.message_id, me.node_id,
                   EXTRACT(EPOCH FROM (
                       MIN(me.action_time) FILTER (WHERE me.action_id = 3) - MIN(me.action_time)
                   )) AS wait_sec
            FROM message_events me
            GROUP BY me.message_id, me.node_id
        ) t
        WHERE wait_sec IS NOT NULL
        GROUP BY node_id
    """)).all())

    return {"window_sec": window_sec, "busy_sec": busy, "wq_min": wq}


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    now = datetime(2026, 1, 1)

    with SessionLocal() as session:
        config = load_simulation_config(now, now)
        names = node_names(session)
        measured = measured_metrics(session)

    lam_by_node = arrival_rates(config)
    metrics: Dict[int, StationMetrics] = {}
    for point_id, point in config.points.items():
        lam = lam_by_node.get(point_id, 0.0)
        mu = 1.0 / point.expected_value
        metrics[point_id] = mmc(point.channels, lam, mu)

    nodes = sorted(metrics)

    # ---- Текстовая таблица --------------------------------------------------
    print("=== Метрики M/M/c по узлам (теория) ===")
    print(f"{'узел':<22}{'c':>3}{'λ':>8}{'μ':>8}{'ρ':>8}{'P_wait':>9}"
          f"{'Lq':>9}{'Wq,мин':>9}{'W,мин':>9}")
    for n in nodes:
        m = metrics[n]
        name = names.get(n, str(n))[:21]
        if m.stable:
            print(f"{name:<22}{m.channels:>3}{m.lam:>8.3f}{m.mu:>8.3f}{m.rho:>8.3f}"
                  f"{m.p_wait:>9.3f}{m.Lq:>9.3f}{m.Wq:>9.3f}{m.W:>9.3f}")
        else:
            print(f"{name:<22}{m.channels:>3}{m.lam:>8.3f}{m.mu:>8.3f}{m.rho:>8.3f}"
                  f"{'  НЕСТАБИЛЬНО (ρ≥1)':>36}")

    print("\n=== Сквозная средняя задержка по датчикам (сумма W по пути) ===")
    for sid in sorted(config.sensors):
        pts = path_points(config, sid)
        if all(metrics[p].stable for p in pts):
            total_w = sum(metrics[p].W for p in pts)
            chain = " → ".join(names.get(p, str(p)) for p in pts)
            print(f"  {names.get(sid, sid)}: {total_w:.2f} мин   ({chain})")
        else:
            print(f"  {names.get(sid, sid)}: ∞ (на пути есть нестабильный узел)")

    # ---- Графики ------------------------------------------------------------
    labels = [names.get(n, str(n)) for n in nodes]
    rho_theory = [metrics[n].rho for n in nodes]
    wq_theory = [metrics[n].Wq if metrics[n].stable else np.nan for n in nodes]

    rho_meas, wq_meas = None, None
    if measured:
        win = measured["window_sec"]
        rho_meas = [
            (measured["busy_sec"].get(n, 0.0) / (win * metrics[n].channels)) if win else 0.0
            for n in nodes
        ]
        wq_meas = [measured["wq_min"].get(n, 0.0) for n in nodes]

    _plot_grouped(labels, rho_theory, rho_meas, "Загрузка узлов ρ: теория vs симуляция",
                  "загрузка", str(OUT_DIR / "utilization.png"),
                  hline=1.0, hlabel="ρ = 1 (предел устойчивости)")

    _plot_grouped(labels, wq_theory, wq_meas, "Среднее ожидание в очереди Wq",
                  "Wq, мин", str(OUT_DIR / "waiting.png"))

    _plot_wq_vs_rho(metrics, names, str(OUT_DIR / "wq_vs_rho.png"))

    _plot_end_to_end(config, metrics, names, str(OUT_DIR / "end_to_end.png"))

    print(f"\nГрафики сохранены в {OUT_DIR}")


def _plot_grouped(labels, theory, measured, title, ylabel, path, hline=None, hlabel=None):
    x = np.arange(len(labels))
    plt.figure(figsize=(11, 5))
    if measured is None:
        plt.bar(x, theory, 0.6, label="теория")
    else:
        w = 0.38
        plt.bar(x - w / 2, theory, w, label="теория")
        plt.bar(x + w / 2, measured, w, label="симуляция")
    if hline is not None:
        plt.axhline(hline, color="red", ls="--", lw=1, label=hlabel)
    plt.xticks(x, labels, rotation=30, ha="right")
    plt.ylabel(ylabel)
    plt.title(title)
    plt.legend()
    plt.grid(axis="y", alpha=0.3)
    plt.tight_layout()
    plt.savefig(path, dpi=120)
    plt.close()


def _plot_wq_vs_rho(metrics, names, path):
    bottleneck = max(metrics, key=lambda n: metrics[n].rho)
    m = metrics[bottleneck]
    rhos = np.linspace(0.05, 0.985, 60)
    wqs = [mmc(m.channels, r * m.channels * m.mu, m.mu).Wq for r in rhos]

    plt.figure(figsize=(9, 5))
    plt.plot(rhos, wqs, lw=2, label=f"Wq(ρ), c={m.channels}")
    if m.stable:
        plt.axvline(m.rho, color="green", ls="--",
                    label=f"текущая ρ={m.rho:.2f}")
        plt.scatter([m.rho], [m.Wq], color="green", zorder=5)
    plt.xlabel("загрузка ρ")
    plt.ylabel("Wq, мин")
    plt.title(f"Взрывной рост ожидания при ρ→1 (узкое место: {names.get(bottleneck, bottleneck)})")
    plt.legend()
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(path, dpi=120)
    plt.close()


def _plot_end_to_end(config, metrics, names, path):
    sensors = sorted(config.sensors)
    totals, labels = [], []
    for sid in sensors:
        pts = path_points(config, sid)
        total = sum(metrics[p].W for p in pts) if all(metrics[p].stable for p in pts) else np.nan
        totals.append(total)
        labels.append(names.get(sid, str(sid)))
    x = np.arange(len(sensors))
    plt.figure(figsize=(10, 5))
    plt.bar(x, totals, 0.6, color="#4c72b0")
    plt.xticks(x, labels, rotation=30, ha="right")
    plt.ylabel("сквозная задержка, мин")
    plt.title("Среднее время прохождения системы по датчикам (теория)")
    plt.grid(axis="y", alpha=0.3)
    plt.tight_layout()
    plt.savefig(path, dpi=120)
    plt.close()


if __name__ == "__main__":
    main()
