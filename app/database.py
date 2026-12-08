from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

from app.config import settings

# The engine is the actual connection to the database
engine = create_engine(settings.database_url)

# Each request to your API gets its own database session
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# All your database models will inerit from this
Base = declarative_base()


# This function gives routes a database sesion and closes it when done
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
