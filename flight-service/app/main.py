import logging
import time

from app.db import run_migrations
from app.server import serve

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def wait_for_db(retries: int = 10, delay: float = 3.0):
    import psycopg2
    from app.db import DATABASE_URL

    for attempt in range(1, retries + 1):
        try:
            conn = psycopg2.connect(DATABASE_URL)
            conn.close()
            logger.info("Database is ready")
            return
        except Exception as exc:
            logger.warning("DB not ready (attempt %d/%d): %s", attempt, retries, exc)
            time.sleep(delay)
    raise RuntimeError("Could not connect to database after multiple retries")


if __name__ == "__main__":
    wait_for_db()
    run_migrations()
    serve()
