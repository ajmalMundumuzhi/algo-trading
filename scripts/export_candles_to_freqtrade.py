
from pathlib import Path
import sys
import json

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy import select

from app.core.database import SessionLocal
from app.models.market_candle import MarketCandle


OUTPUT_DIR = PROJECT_ROOT / "user_data" / "data" / "binance"
TIMEFRAME = "1h"


def export_candles():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    db = SessionLocal()

    try:
        symbols = db.execute(
            select(MarketCandle.symbol)
            .where(MarketCandle.timeframe == TIMEFRAME)
            .distinct()
            .order_by(MarketCandle.symbol)
        ).scalars().all()

        if not symbols:
            print("No historical candles found in the database.")
            return

        total_candles = 0
        exported_symbols = 0

        for symbol in symbols:
            candles = db.execute(
                select(MarketCandle)
                .where(
                    MarketCandle.symbol == symbol,
                    MarketCandle.timeframe == TIMEFRAME,
                )
                .order_by(MarketCandle.timestamp)
            ).scalars().all()

            if not candles:
                continue

            data = []

            for candle in candles:
                timestamp_ms = int(
                    candle.timestamp.timestamp() * 1000
                )

                data.append([
                    timestamp_ms,
                    float(candle.open),
                    float(candle.high),
                    float(candle.low),
                    float(candle.close),
                    float(candle.volume),
                ])

            filename = (
                symbol.replace("/", "_")
                .replace(":", "_")
            )

            output_file = (
                OUTPUT_DIR / f"{filename}-{TIMEFRAME}.json"
            )

            with output_file.open(
                "w",
                encoding="utf-8"
            ) as file:
                json.dump(
                    data,
                    file,
                    separators=(",", ":")
                )

            exported_symbols += 1
            total_candles += len(data)

            print(
                f"Exported {symbol}: {len(data)} candles"
            )

        print("\nExport completed")
        print(f"Symbols exported: {exported_symbols}")
        print(f"Total candles exported: {total_candles}")
        print(f"Output directory: {OUTPUT_DIR}")

    except Exception:
        print("Historical candle export failed.")
        raise

    finally:
        db.close()


if __name__ == "__main__":
    export_candles()
