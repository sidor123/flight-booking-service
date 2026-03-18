import os
import logging
import psycopg2
from psycopg2.extras import RealDictCursor

logger = logging.getLogger(__name__)

DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql://booking_user:booking_pass@booking-db:5432/booking_db"
)


def get_connection():
    return psycopg2.connect(DATABASE_URL, cursor_factory=RealDictCursor)


def run_migrations():
    migrations_dir = os.path.join(os.path.dirname(__file__), "..", "migrations")
    migration_file = os.path.join(migrations_dir, "V1__init.sql")

    logger.info("Running migrations from %s", migration_file)
    with open(migration_file, "r") as f:
        sql = f.read()

    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(sql)
        logger.info("Migrations applied successfully")
    finally:
        conn.close()
