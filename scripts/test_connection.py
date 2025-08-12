from sqlalchemy import create_engine
from dotenv import load_dotenv
import os

# Load .env
load_dotenv()

# Read env vars by their KEYS
DB_USER = os.environ.get("DB_USER")
DB_PASSWORD = os.environ.get("DB_PASSWORD")
DB_HOST = os.environ.get("DB_HOST")
DB_PORT = os.environ.get("DB_PORT", "5432")
DB_NAME = os.environ.get("DB_NAME")

# Quick sanity check (optional)
for k, v in {
    "DB_USER": DB_USER,
    "DB_PASSWORD": "***" if DB_PASSWORD else None,
    "DB_HOST": DB_HOST,
    "DB_PORT": DB_PORT,
    "DB_NAME": DB_NAME,
}.items():
    print(f"{k}: {v}")

# Build connection URL
url = f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
engine = create_engine(url)

try:
    with engine.connect() as conn:
        result = conn.execute("SELECT 1").scalar()
        print(f"Connection successful ✅, test query result: {result}")
except Exception as e:
    print(f"❌ Connection failed: {e}")
