
import json
from datetime import datetime, timezone

from redis.exceptions import RedisError

from app.core.redis import redis_client


SAFE_MODE_KEY = "guardian:safe_mode"
KILL_SWITCH_KEY = "guardian:kill_switch"


class TradingPausedError(PermissionError):
    pass


async def activate_safe_mode(reason: str) -> dict:
    payload = {
        "active": True,
        "reason": reason,
        "activated_at": datetime.now(timezone.utc).isoformat(),
    }

    try:
        await redis_client.set(SAFE_MODE_KEY, json.dumps(payload))
    except RedisError as exc:
        raise RuntimeError(
            "Cannot activate safe mode because Redis is unavailable"
        ) from exc

    return payload


async def deactivate_safe_mode() -> None:
    try:
        await redis_client.delete(SAFE_MODE_KEY)
    except RedisError as exc:
        raise RuntimeError(
            "Cannot deactivate safe mode because Redis is unavailable"
        ) from exc


async def activate_kill_switch(reason: str) -> dict:
    payload = {
        "active": True,
        "reason": reason,
        "activated_at": datetime.now(timezone.utc).isoformat(),
    }

    try:
        await redis_client.set(KILL_SWITCH_KEY, json.dumps(payload))
    except RedisError as exc:
        raise RuntimeError(
            "Cannot activate kill switch because Redis is unavailable"
        ) from exc

    return payload


async def get_safety_status() -> dict:
    try:
        safe_mode_value, kill_switch_value = await redis_client.mget(
            SAFE_MODE_KEY,
            KILL_SWITCH_KEY,
        )
    except RedisError as exc:
        raise RuntimeError(
            "Safety state unavailable: Redis connection failed"
        ) from exc

    safe_mode = (
        json.loads(safe_mode_value)
        if safe_mode_value
        else {"active": False}
    )

    kill_switch = (
        json.loads(kill_switch_value)
        if kill_switch_value
        else {"active": False}
    )

    return {
        "safe_mode": safe_mode,
        "kill_switch": kill_switch,
        "entries_allowed": not (
            safe_mode.get("active")
            or kill_switch.get("active")
        ),
    }


async def ensure_entries_allowed() -> None:
    status = await get_safety_status()

    if status["kill_switch"]["active"]:
        reason = status["kill_switch"].get(
            "reason",
            "Emergency kill switch is active",
        )
        raise TradingPausedError(reason)

    if status["safe_mode"]["active"]:
        reason = status["safe_mode"].get(
            "reason",
            "Guardian safe mode is active",
        )
        raise TradingPausedError(reason)
