from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from settings import get_database_url

class Base(DeclarativeBase):
    pass

engine = create_engine(get_database_url("psycopg2"))
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)