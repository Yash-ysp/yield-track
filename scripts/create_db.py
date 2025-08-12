import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

# Load .env variables
load_dotenv()

# Build connection URL to default 'postgres' DB
url = f"postgresql+psycopg2://{os.environ['DB_USER']}:{os.environ['DB_PASSWORD']}@{os.environ['DB_HOST']}:{os.environ['DB_PORT']}/postgres"

# Connect with autocommit so CREATE DATABASE works
engine = create_engine(url, isolation_level="AUTOCOMMIT")

# Create the 'yieldtrack' database
with engine.connect() as conn:
    conn.execute(text("CREATE DATABASE yieldtrack"))

print("✅ Created database: yieldtrack")
