
from app.agents.strategy.schemas import StrategyConfig
from app.agents.strategy.strategies.trial_strategy import TrialStrategy


class ClientStrategy(TrialStrategy):

    def __init__(self, config: StrategyConfig):
        super().__init__()
        self.config = config
