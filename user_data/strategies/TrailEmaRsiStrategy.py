
from datetime import datetime

import talib.abstract as ta
from pandas import DataFrame

from freqtrade.persistence import Trade
from freqtrade.strategy import IStrategy


class TrialEmaRsiStrategy(IStrategy):
    INTERFACE_VERSION = 3

    timeframe = "1h"
    can_short = False
    startup_candle_count = 60

    minimal_roi = {
        "0": 100
    }

    stoploss = -0.02

    trailing_stop = False
    process_only_new_candles = True
    use_exit_signal = True
    exit_profit_only = False
    ignore_roi_if_entry_signal = False

    fast_ema_period = 20
    slow_ema_period = 50
    rsi_period = 14
    rsi_buy_threshold = 65
    rsi_sell_threshold = 70
    volume_period = 20
    volume_multiplier = 1.2
    take_profit_pct = 4.0

    order_types = {
        "entry": "limit",
        "exit": "limit",
        "stoploss": "market",
        "stoploss_on_exchange": False
    }

    def populate_indicators(
        self,
        dataframe: DataFrame,
        metadata: dict
    ) -> DataFrame:

        dataframe["ema_fast"] = ta.EMA(
            dataframe,
            timeperiod=self.fast_ema_period
        )

        dataframe["ema_slow"] = ta.EMA(
            dataframe,
            timeperiod=self.slow_ema_period
        )

        dataframe["rsi"] = ta.RSI(
            dataframe,
            timeperiod=self.rsi_period
        )

        dataframe["volume_average"] = (
            dataframe["volume"]
            .rolling(self.volume_period)
            .mean()
            .shift(1)
        )

        return dataframe

    def populate_entry_trend(
        self,
        dataframe: DataFrame,
        metadata: dict
    ) -> DataFrame:

        bullish_crossover = (
            (dataframe["ema_fast"] > dataframe["ema_slow"])
            & (
                dataframe["ema_fast"].shift(1)
                <= dataframe["ema_slow"].shift(1)
            )
        )

        volume_confirmation = (
            dataframe["volume"]
            >= dataframe["volume_average"] * self.volume_multiplier
        )

        entry_condition = (
            bullish_crossover
            & (dataframe["rsi"] < self.rsi_buy_threshold)
            & volume_confirmation
            & (dataframe["volume"] > 0)
        )

        dataframe.loc[
            entry_condition,
            ["enter_long", "enter_tag"]
        ] = (1, "ema_rsi_volume")

        return dataframe

    def populate_exit_trend(
        self,
        dataframe: DataFrame,
        metadata: dict
    ) -> DataFrame:

        bearish_crossover = (
            (dataframe["ema_fast"] < dataframe["ema_slow"])
            & (
                dataframe["ema_fast"].shift(1)
                >= dataframe["ema_slow"].shift(1)
            )
        )

        rsi_overbought = (
            dataframe["rsi"] >= self.rsi_sell_threshold
        )

        dataframe.loc[
            rsi_overbought,
            ["exit_long", "exit_tag"]
        ] = (1, "rsi_overbought")

        dataframe.loc[
            bearish_crossover,
            ["exit_long", "exit_tag"]
        ] = (1, "bearish_ema_crossover")

        return dataframe

    def custom_exit(
        self,
        pair: str,
        trade: Trade,
        current_time: datetime,
        current_rate: float,
        current_profit: float,
        **kwargs
    ) -> str | None:

        take_profit_price = trade.open_rate * (
            1 + self.take_profit_pct / 100
        )

        if current_rate >= take_profit_price:
            return "take_profit"

        return None
