from sqlalchemy import create_engine, text
from dotenv import load_dotenv
import os

load_dotenv()
url = f"postgresql+psycopg2://{os.environ['DB_USER']}:{os.environ['DB_PASSWORD']}@{os.environ['DB_HOST']}:{os.environ['DB_PORT']}/{os.environ['DB_NAME']}"
engine = create_engine(url)

with engine.connect() as conn:
    total = conn.execute(text("SELECT COUNT(*) FROM fact_yield_weather")).scalar()
    print("Rows in fact_yield_weather:", total)
