"""Prints the SQL seed workflow. Neon credentials are read from DATABASE_URL."""
from pathlib import Path

print("Use app/database/schema.sql to create PostgreSQL tables.")
print("Mock JSON files in data/ are loaded automatically by PostgresStore.")
schema = Path(__file__).resolve().parents[1] / "app" / "database" / "schema.sql"
print(f"Schema: {schema}")
