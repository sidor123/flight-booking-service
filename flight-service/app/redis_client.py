import os
import json
import logging
import redis

logger = logging.getLogger(__name__)

REDIS_URL = os.environ.get("REDIS_URL", "redis://redis:6379/0")
CACHE_TTL = int(os.environ.get("CACHE_TTL", "300"))  # 5 minutes default

_client = None


def get_redis():
    global _client
    if _client is None:
        _client = redis.from_url(REDIS_URL, decode_responses=True)
    return _client


def cache_get(key: str):
    try:
        value = get_redis().get(key)
        if value is None:
            logger.info("cache miss: %s", key)
            return None
        logger.info("cache hit: %s", key)
        return json.loads(value)
    except Exception as exc:
        logger.warning("Redis get error for key %s: %s", key, exc)
        return None


def cache_set(key: str, data, ttl: int = CACHE_TTL):
    try:
        get_redis().setex(key, ttl, json.dumps(data))
        logger.debug("cache set: %s (ttl=%ds)", key, ttl)
    except Exception as exc:
        logger.warning("Redis set error for key %s: %s", key, exc)


def cache_delete(key: str):
    try:
        get_redis().delete(key)
        logger.debug("cache invalidated: %s", key)
    except Exception as exc:
        logger.warning("Redis delete error for key %s: %s", key, exc)


def flight_key(flight_id: str) -> str:
    return f"flight:{flight_id}"


def search_key(origin: str, destination: str, date: str) -> str:
    return f"search:{origin}:{destination}:{date}"
