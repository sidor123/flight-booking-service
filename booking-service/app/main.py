import logging
import time

import psycopg2
import uvicorn
from fastapi import FastAPI

from app.db import DATABASE_URL, run_migrations
from app.routes import router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def wait_for_db(retries: int = 10, delay: float = 3.0):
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


app = FastAPI(title="Booking Service", version="1.0.0")
app.include_router(router)


@app.get("/health")
def health():
    return {"status": "ok"}


if __name__ == "__main__":
    wait_for_db()
    run_migrations()
    uvicorn.run(app, host="0.0.0.0", port=8080, log_level="info")
