from app.agents.strategy import StrategyEngine, StrategyRegistry, TrialStrategy
from app.agents.strategy.schemas import SignalDirection


def test_strategy_registers_and_evaluates():
    registry = StrategyRegistry()
    registry.register(TrialStrategy())

    engine = StrategyEngine(registry)
    signal = engine.evaluate("trial_ema_rsi", "BTC/USDT", [])

    assert signal.strategy_id == "trial_ema_rsi"
    assert signal.symbol == "BTC/USDT"
    assert signal.direction == SignalDirection.HOLD


def test_registry_lists_registered_strategy():
    registry = StrategyRegistry()
    registry.register(TrialStrategy())

    assert "trial_ema_rsi" in registry.list_strategies()
    