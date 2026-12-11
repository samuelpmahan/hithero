"""Database engine, session factory, the get_db dependency, and the declarative base.

Route handlers take a session with  `db: Session = Depends(get_db)`.  FastAPI
opens it for the request and closes it when the request finishes, even when
the handler raises. Code that runs outside a request (the scheduled jobs in
services/jobs.py) opens its own with SessionLocal() and closes it itself.
"""
from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import Session, sessionmaker

from app.config import settings

# URL.create escapes special characters, so a password containing @, / or :
# can't break the connection string the way an f-string could.
SQLALCHEMY_DATABASE_URL = URL.create(
    "mssql+pyodbc",
    username=settings.database_uid,
    password=settings.database_password,
    host=settings.database_server,
    port=settings.database_port,
    database=settings.database_name,
    query={"driver": settings.database_driver, **settings.database_options},
)

# pool_pre_ping checks a pooled connection before handing it out, so the first
# request after Azure SQL drops an idle connection doesn't fail.
engine = create_engine(SQLALCHEMY_DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
