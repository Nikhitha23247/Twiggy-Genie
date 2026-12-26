
from pathlib import Path
import os

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy import inspect, text

from Backend.models import Base

BASE_DIR = Path(__file__).resolve().parent

DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'twiggy.db'}")

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)


def create_tables():
    Base.metadata.create_all(bind=engine)
    # Lightweight SQLite migration for databases created by earlier project versions.
    inspector = inspect(engine)
    if "users" in inspector.get_table_names():
        user_columns = {c["name"] for c in inspector.get_columns("users")}
        with engine.begin() as conn:
            if "latitude" not in user_columns:
                conn.execute(text("ALTER TABLE users ADD COLUMN latitude FLOAT"))
            if "longitude" not in user_columns:
                conn.execute(text("ALTER TABLE users ADD COLUMN longitude FLOAT"))
    if "carts" in inspector.get_table_names():
        columns = {c["name"] for c in inspector.get_columns("carts")}
        if "high_value_confirmed" not in columns:
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE carts ADD COLUMN high_value_confirmed BOOLEAN NOT NULL DEFAULT 0"))


def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()
