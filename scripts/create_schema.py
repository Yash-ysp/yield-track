from sqlalchemy import create_engine
from dotenv import load_dotenv
import os, pathlib

load_dotenv()
url = f"postgresql+psycopg2://{os.environ['DB_USER']}:{os.environ['DB_PASSWORD']}@{os.environ['DB_HOST']}:{os.environ['DB_PORT']}/{os.environ['DB_NAME']}"
engine = create_engine(url)

sql_path = pathlib.Path("config/schema.sql")
with engine.begin() as conn:
    conn.exec_driver_sql(sql_path.read_text(encoding="utf-8"))
print("✅ Schema created")
