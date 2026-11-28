
import json
import re
from datetime import datetime, timezone

from redis.exceptions import RedisError

from app.core.redis import redis_client


HEARTBEAT_PREFIX = "guardian:heartbeat:"
COMPONENTS_KEY = "guardian:components"
DEFAULT_HEARTBEAT_TTL = 45

COMPONENT_NAME_PATTERN = re.compile(r"^[a-zA-Z0-9_.-]{1,80}$")


def validate_component_name(component: str) -> None:
    if not COMPONENT_NAME_PATTERN.fullmatch(component):
        raise ValueError("Invalid heartbeat component name")


async def publish_heartbeat(
    component: str,
    metadata: dict | None = None,
    ttl: int = DEFAULT_HEARTBEAT_TTL,
) -> dict:
    validate_component_name(component)

    if ttl < 5:
        raise ValueError("Heartbeat TTL must be at least 5 seconds")

    payload = {
        "component": component,
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "metadata": metadata or {},
    }

    key = f"{HEARTBEAT_PREFIX}{component}"

    try:
        await redis_client.set(
            key,
            json.dumps(payload),
            ex=ttl,
        )
        await redis_client.sadd(COMPONENTS_KEY, component)
    except RedisError as exc:
        raise RuntimeError(
            f"Failed to publish heartbeat for {component}"
        ) from exc

    return payload


async def get_component_heartbeats() -> list[dict]:
    try:
        components = await redis_client.smembers(COMPONENTS_KEY)
        results = []

        for component in sorted(components):
            key = f"{HEARTBEAT_PREFIX}{component}"
            value = await redis_client.get(key)
            ttl = await redis_client.ttl(key)

            if value is None:
                results.append({
                    "component": component,
                    "status": "missing",
                    "ttl_seconds": ttl,
                    "heartbeat": None,
                })
                continue

            results.append({
                "component": component,
                "status": "healthy",
                "ttl_seconds": ttl,
                "heartbeat": json.loads(value),
            })

        return results

    except RedisError as exc:
        raise RuntimeError(
            "Failed to read component heartbeats"
        ) from exc
