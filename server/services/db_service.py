from sqlalchemy import create_engine, Column, String, Float
from sqlalchemy.orm import declarative_base, sessionmaker
import uuid

from server.utils.general import get_data_dir

Base = declarative_base()
import os


db_path = os.path.join(get_data_dir(), "flights.db")

engine = create_engine(f"sqlite:///{db_path}", echo=False)

SessionLocal = sessionmaker(bind=engine)

class FlightSegmentDB(Base):
    __tablename__ = "flight_segments"
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    from_airport = Column(String)
    to_airport = Column(String)
    flight_number = Column(String)
    airline = Column(String)
    departure_time = Column(String)  # Store as ISO format string
    arrival_time = Column(String)  # Store as ISO format string

Base.metadata.create_all(engine)
