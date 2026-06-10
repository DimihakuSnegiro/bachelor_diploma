import time
import sys
from datetime import datetime, timedelta
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

import simulation.simulation as sim_module
from simulation.simulation import SimulationEngine, SimulationHistory
from simulation.simulation_settings import SimulationConfig
from domain.sensor import Sensor
from domain.processing_point import ProcessingPoint
from domain.group import Group

START = datetime(2026, 1, 1)

# ---- Бенч 1: чистая скорость движка (запись в БД отключена) ----
counter = {"n": 0}
sim_module.write_dynamics = lambda m, e: counter.__setitem__("n", counter["n"] + len(m) + len(e))

interval = 0.01   # минут между обнаружениями (стабильный режим)
window = 3000     # минут
sensors = {1: Sensor(1, START, 1, interval, 0.0)}
points = {p: ProcessingPoint(p, 1, 0.002, 0.0, 1) for p in (2, 3, 4)}
groups = {1: Group(1, 1, 1, 1, 1000.0, 0.0)}
next_node = {1: 2, 2: 3, 3: 4, 4: None}
cfg = SimulationConfig(START, START + timedelta(minutes=window),
                       sensors, points, groups, next_node, True)

t0 = time.perf_counter()
SimulationEngine(cfg, SimulationHistory()).run_simulation()
dt = time.perf_counter() - t0
print(f"[Движок без БД] событий={counter['n']:,} | время={dt:.2f}s | {counter['n']/dt:,.0f} соб/с")

# ---- Бенч 2: скорость записи динамики в Postgres ----
from db.dynamics import reset_dynamics, write_dynamics

reset_dynamics()
M = 50_000
msgs = [{"group_id": 1, "object_id": 1, "sensor_id": 1, "trigger_number": i,
         "detection_time": START, "relevance_time": START + timedelta(minutes=30)}
        for i in range(1, M + 1)]
evs = [{"group_id": 1, "object_id": 1, "sensor_id": 1, "trigger_number": i,
        "node_id": node, "action_id": 3, "action_time": START}
       for i in range(1, M + 1) for node in (2, 3, 4)]
rows = M + len(evs)
t0 = time.perf_counter()
write_dynamics(msgs, evs)
dt = time.perf_counter() - t0
print(f"[Запись в БД]   строк={rows:,} | время={dt:.2f}s | {rows/dt:,.0f} строк/с")
reset_dynamics()
