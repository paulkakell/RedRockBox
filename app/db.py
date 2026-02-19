import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from .models import Base

PANEL_DB_PATH = os.getenv("ISPBOX_PANEL_DB", "/data/panel.db")
PANEL_DB_URL = f"sqlite:///{PANEL_DB_PATH}"

engine = create_engine(
    PANEL_DB_URL,
    connect_args={"check_same_thread": False},
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def init_panel_db():
    os.makedirs(os.path.dirname(PANEL_DB_PATH), exist_ok=True)
    Base.metadata.create_all(bind=engine)
