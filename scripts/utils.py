import os
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

# Load variables from .env into environment (so os.environ can read them)
load_dotenv()

def get_engine() -> Engine:
    """
    Builds a SQLAlchemy Engine using credentials from .env.
    Example DB URL: postgresql+psycopg2://user:pass@host:port/dbname
    """
    host = os.environ["DB_HOST"]                 # database host
    port = os.environ.get("DB_PORT", "5432")     # database port (default 5432)
    db   = os.environ["DB_NAME"]                 # database name
    user = os.environ["DB_USER"]                 # database username
    pw   = os.environ["DB_PASSWORD"]             # database password
    url = f"postgresql+psycopg2://{user}:{pw}@{host}:{port}/{db}"
    return create_engine(url, pool_pre_ping=True)

def get_env(key: str, default=None):
    """
    Helper to read any environment variable (falls back to default if missing).
    """
    return os.environ.get(key, default)
