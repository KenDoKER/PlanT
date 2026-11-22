from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from .config import database_url

engine = create_engine(database_url(), pool_pre_ping=True)
Session = sessionmaker(engine, expire_on_commit=False)
