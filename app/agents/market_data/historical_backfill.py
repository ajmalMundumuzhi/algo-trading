
import logging
from datetime import datetime, timedelta, timezone

import ccxt.async_support as ccxt
from sqlalchemy import select

from app.agents.market_data.candle_filter import filter_closed_candles
from app.agents.market_data.repository import upsert_candles
from app.agents.market_data.validator import validate_candles
from app.core.database import SessionLocal
from app.integrations.exchange.client import create_exchange_client
from app.models.market_asset import MarketAsset
from app.utils.retry import retry_async

logger = logging.getLogger(__name__)

RETRYABLE_EXCHANGE_ERRORS = (
    ccxt.NetworkError,
    ccxt.ExchangeNotAvailable,
    ccxt.RequestTimeout,
    ccxt.DDoSProtection,
    ccxt.RateLimitExceeded,
)

SUPPORTED_TIMEFRAMES = {
    "1m": 60,
    "5m": 300,
    "15m": 900,
    "30m": 1800,
    "1h": 3600,
    "4h": 14400,
    "1d": 86400,
}

MAX_PAGE_LIMIT = 1000


def convert_exchange_candles(raw_candles: list) -> list[dict]:
    candles = []

    for row in raw_candles:
        if len(row) < 6:
            continue

        timestamp, open_price, high, low, close, volume = row

        candles.append({
            "timestamp": datetime.fromtimestamp(
                timestamp / 1000,
                tz=timezone.utc,
            ),
            "open": open_price,
            "high": high,
            "low": low,
            "close": close,
            "volume": volume,
        })

    return candles


def count_candle_gaps(
    candles: list[dict],
    timeframe_seconds: int,
) -> int:
    if len(candles) < 2:
        return 0

    timestamps = sorted({
        int(candle["timestamp"].timestamp())
        for candle in candles
    })

    gaps = 0

    for previous, current in zip(timestamps, timestamps[1:]):
        difference = current - previous

        if difference > timeframe_seconds:
            gaps += max(
                0,
                (difference // timeframe_seconds) - 1,
            )

    return gaps


async def fetch_historical_candles(
    exchange,
    symbol: str,
    timeframe: str,
    start_time: datetime,
    end_time: datetime,
    page_limit: int = MAX_PAGE_LIMIT,
) -> list[dict]:
    if timeframe not in SUPPORTED_TIMEFRAMES:
        raise ValueError(
            f"Unsupported timeframe: {timeframe}"
        )

    if start_time.tzinfo is None or end_time.tzinfo is None:
        raise ValueError("Start and end times must be timezone-aware.")

    if start_time >= end_time:
        raise ValueError("Start time must be earlier than end time.")

    if not 1 <= page_limit <= MAX_PAGE_LIMIT:
        raise ValueError(
            f"Page limit must be between 1 and {MAX_PAGE_LIMIT}."
        )

    interval_ms = SUPPORTED_TIMEFRAMES[timeframe] * 1000
    cursor = int(start_time.timestamp() * 1000)
    end_ms = int(end_time.timestamp() * 1000)

    all_candles = {}

    while cursor < end_ms:
        raw_candles = await retry_async(
            lambda: exchange.fetch_ohlcv(
                symbol,
                timeframe=timeframe,
                since=cursor,
                limit=page_limit,
            ),
            retry_on=RETRYABLE_EXCHANGE_ERRORS,
        )

        if not raw_candles:
            break

        converted = convert_exchange_candles(raw_candles)

        if not converted:
            break

        valid_candles = validate_candles(converted)

        for candle in valid_candles:
            timestamp_ms = int(
                candle["timestamp"].timestamp() * 1000
            )

            if cursor <= timestamp_ms < end_ms:
                all_candles[timestamp_ms] = candle

        last_timestamp = max(
            int(row[0])
            for row in raw_candles
        )

        if last_timestamp < cursor:
            raise RuntimeError(
                f"Exchange pagination did not advance for {symbol}."
            )

        next_cursor = last_timestamp + interval_ms

        if next_cursor <= cursor:
            raise RuntimeError(
                f"Invalid pagination cursor for {symbol}."
            )

        cursor = next_cursor

        if last_timestamp + interval_ms >= end_ms:
            break

    ordered_candles = [
        all_candles[timestamp]
        for timestamp in sorted(all_candles)
    ]

    return filter_closed_candles(
        ordered_candles,
        timeframe,
        now=end_time,
    )


async def run_historical_backfill(
    days: int = 90,
    timeframe: str = "1h",
    page_limit: int = MAX_PAGE_LIMIT,
    symbols: list[str] | None = None,
) -> dict:
    result = {
        "status": "running",
        "timeframe": timeframe,
        "requested_days": days,
        "symbols_processed": 0,
        "symbols_failed": 0,
        "symbols_skipped": 0,
        "candles_fetched": 0,
        "candles_upserted": 0,
        "missing_intervals": 0,
        "start_time": None,
        "end_time": None,
        "errors": [],
    }

    exchange = None

    try:
        if days < 1:
            raise ValueError("days must be positive.")

        if timeframe not in SUPPORTED_TIMEFRAMES:
            raise ValueError(
                f"Unsupported timeframe: {timeframe}"
            )

        if not 1 <= page_limit <= MAX_PAGE_LIMIT:
            raise ValueError(
                f"page_limit must be between 1 and {MAX_PAGE_LIMIT}."
            )

        end_time = datetime.now(timezone.utc)
        start_time = end_time - timedelta(days=days)

        result["start_time"] = start_time.isoformat()
        result["end_time"] = end_time.isoformat()

        exchange = create_exchange_client()

        await exchange.load_markets()

        if not exchange.timeframes or timeframe not in exchange.timeframes:
            raise ValueError(
                f"Timeframe {timeframe} is not supported by {exchange.id}."
            )

        with SessionLocal() as db:
            query = select(MarketAsset).where(
                MarketAsset.is_active.is_(True)
            ).order_by(MarketAsset.binance_pair)

            if symbols:
                query = query.where(
                    MarketAsset.binance_pair.in_(symbols)
                )

            assets = db.execute(query).scalars().all()

            asset_records = [
                (asset.id, asset.binance_pair)
                for asset in assets
            ]

        if not asset_records:
            result["status"] = "no_eligible_assets"
            return result

        timeframe_seconds = SUPPORTED_TIMEFRAMES[timeframe]

        for asset_id, symbol in asset_records:
            try:
                if symbol not in exchange.markets:
                    result["symbols_skipped"] += 1
                    result["errors"].append({
                        "symbol": symbol,
                        "error": "Market is not available on the exchange.",
                    })
                    continue

                candles = await fetch_historical_candles(
                    exchange=exchange,
                    symbol=symbol,
                    timeframe=timeframe,
                    start_time=start_time,
                    end_time=end_time,
                    page_limit=page_limit,
                )

                if not candles:
                    result["symbols_skipped"] += 1
                    continue

                gaps = count_candle_gaps(
                    candles,
                    timeframe_seconds,
                )

                with SessionLocal() as db:
                    saved_count = upsert_candles(
                        db=db,
                        asset_id=asset_id,
                        symbol=symbol,
                        timeframe=timeframe,
                        candles=candles,
                    )

                result["candles_fetched"] += len(candles)
                result["candles_upserted"] += saved_count
                result["missing_intervals"] += gaps
                result["symbols_processed"] += 1

                logger.info(
                    "Backfilled %s: %s candles, %s missing intervals",
                    symbol,
                    len(candles),
                    gaps,
                )

            except Exception as exc:
                logger.exception(
                    "Historical backfill failed for %s",
                    symbol,
                )

                result["symbols_failed"] += 1
                result["errors"].append({
                    "symbol": symbol,
                    "error": str(exc),
                })

        if result["symbols_failed"]:
            result["status"] = "partial"
        else:
            result["status"] = "success"

    except Exception as exc:
        logger.exception("Historical backfill failed")

        result["status"] = "failed"
        result["errors"].append({
            "error": str(exc),
        })

    finally:
        if exchange is not None:
            try:
                await exchange.close()
            except Exception as exc:
                logger.exception(
                    "Failed to close exchange client"
                )

                result["errors"].append({
                    "error": f"Exchange cleanup failed: {exc}",
                })

    logger.info("Historical backfill result: %s", result)

    return result
