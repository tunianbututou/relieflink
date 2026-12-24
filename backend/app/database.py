import os
from pathlib import Path
from sqlalchemy import create_engine, event
from sqlalchemy.orm import declarative_base, sessionmaker

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.environ.get("RELIEFLINK_DB", str(BASE_DIR / "relief.db")))
UPLOAD_DIR = BASE_DIR / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

engine = create_engine(
    f"sqlite:///{DB_PATH}",
    connect_args={"check_same_thread": False},
    future=True,
)

@event.listens_for(engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA busy_timeout=30000")
    cursor.close()

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def ensure_db_schema():
    from . import models as _models  # noqa: F401 确保模型已注册到 Base.metadata

    Base.metadata.create_all(bind=engine)
    with engine.begin() as conn:
        cols = {r[1] for r in conn.exec_driver_sql("PRAGMA table_info(certificates)").fetchall()}
        if "claim_id" not in cols:
            conn.exec_driver_sql("ALTER TABLE certificates ADD COLUMN claim_id INTEGER")
        if "shipment_id" not in cols:
            conn.exec_driver_sql("ALTER TABLE certificates ADD COLUMN shipment_id INTEGER")
        claim_cols = {r[1] for r in conn.exec_driver_sql("PRAGMA table_info(claims)").fetchall()}
        if "picked_at" not in claim_cols:
            conn.exec_driver_sql("ALTER TABLE claims ADD COLUMN picked_at DATETIME")

    index_ddls = [
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_certificates_claim_id ON certificates(claim_id) WHERE claim_id IS NOT NULL",
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_certificates_shipment_id ON certificates(shipment_id) WHERE shipment_id IS NOT NULL",
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_user_badges_user_code ON user_badges(user_id, code)",
    ]
    for ddl in index_ddls:
        try:
            with engine.begin() as conn:
                conn.exec_driver_sql(ddl)
        except Exception:
            pass
