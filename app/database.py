"""Database engine, session factory, and declarative base."""
from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

from app.config import settings

SQLALCHEMY_DATABASE_URL = (
    f"mssql+pyodbc://{settings.database_uid}:{settings.database_password}@{settings.database_server}:{settings.database_port}"
    f"/{settings.database_name}?driver=ODBC+Driver+18+for+SQL+Server"
)

engine = create_engine(SQLALCHEMY_DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()