from app.agents.strategy.schemas import StrategyConfig
from app.agents.strategy.strategies.trial_strategy import TrialStrategy


class ClientStrategy(TrialStrategy):
    def __init__(self, config: StrategyConfig | None = None):
        super().__init__(
            config or StrategyConfig(
                strategy_id="client_ema_rsi",
                fast_ema_period=20,
                slow_ema_period=50,
                rsi_period=14,
                rsi_buy_threshold=65,
                rsi_sell_threshold=70,
                stop_loss_pct=2,
                take_profit_pct=4,
                require_volume_confirmation=True,
                volume_period=20,
                volume_multiplier=1.2,
            )
        )