from datetime import datetime

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from simulation.engine import SimulationEngine
from simulation.history import SimulationHistory
from db.postgres_writer import PostgresEventWriter
from db.repository import load_simulation_config
from settings import get_database_url


START = datetime(2026, 5, 6, 16, 10, 0)
END   = datetime(2026, 5, 6, 18, 10, 0)

engine = create_engine(get_database_url())

with Session(engine) as session:
    simulation_config = load_simulation_config(
        session,
        start=START,
        end=END,
        process_expired_data=True,
    )

with PostgresEventWriter() as writer:
    history = SimulationHistory(writer=writer)
    sim_engine = SimulationEngine(settings=simulation_config, event_history=history)
    sim_engine.run_simulation()
