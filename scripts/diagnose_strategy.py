
import asyncio
import json

from app.integrations.exchange import create_exchange_client
from app.agents.market_data.collector import fetch_market_snapshot
from app.agents.strategy.engine import StrategyEngine
from app.agents.strategy.registry import StrategyRegistry
from app.agents.strategy.strategies.trial_strategy import TrialStrategy


async def main():
    symbol = "BTC/USDT"
    timeframe = "1h"

    exchange = create_exchange_client()

    try:
        await exchange.load_markets()

        snapshot = await fetch_market_snapshot(
            exchange,
            symbol=symbol,
            timeframe=timeframe,
            limit=100,
        )

        candles = snapshot["candles"]

        registry = StrategyRegistry()
        registry.register(TrialStrategy())

        engine = StrategyEngine(registry)

        signal = engine.evaluate(
            strategy_id="trial_ema_rsi",
            symbol=symbol,
            candles=candles,
        )

        print("\n========== MARKET DATA ==========")
        print("Symbol:", symbol)
        print("Timeframe:", timeframe)
        print("Closed candles:", len(candles))
        print("Rejected candles:", snapshot["rejected_candles"])
        print("Incomplete candles:", snapshot["incomplete_candles"])

        print("\n========== STRATEGY RESULT ==========")
        print("Direction:", signal.direction.value)
        print("Reason:", signal.reason)

        print("\n========== INDICATORS ==========")
        print(
            json.dumps(
                signal.metadata,
                indent=4,
                default=str,
            )
        )

        print("\n========== PRICE LEVELS ==========")
        print("Entry:", signal.entry)
        print("Stop loss:", signal.stop_loss)
        print("Take profit:", signal.take_profit)

    finally:
        await exchange.close()


if __name__ == "__main__":
    asyncio.run(main())
