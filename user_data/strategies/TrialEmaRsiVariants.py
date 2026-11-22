
from TrailEmaRsiStrategy import TrialEmaRsiStrategy


class TrialEmaRsiFast1030(TrialEmaRsiStrategy):
    fast_ema_period = 10
    slow_ema_period = 30
    rsi_period = 14


class TrialEmaRsiFast1226(TrialEmaRsiStrategy):
    fast_ema_period = 12
    slow_ema_period = 26
    rsi_period = 14


class TrialEmaRsiRsi21(TrialEmaRsiStrategy):
    fast_ema_period = 20
    slow_ema_period = 50
    rsi_period = 21
