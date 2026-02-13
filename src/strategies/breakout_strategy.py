"""Breakout strategy using support/resistance and volume."""

import pandas as pd
from typing import Dict
from .base_strategy import BaseStrategy
from ..indicators.technical_indicators import TechnicalIndicators
import logging


logger = logging.getLogger(__name__)


class BreakoutStrategy(BaseStrategy):
    """
    Breakout strategy using moving averages and volume confirmation.

    Entry signals:
    - BUY: Price breaks above resistance (SMA) with high volume
    - SELL: Price breaks below support (SMA) with high volume

    Exit signals:
    - Exit long: Price falls below fast SMA
    - Exit short: Price rises above fast SMA
    """

    def __init__(self, config: Dict):
        """Initialize breakout strategy."""
        super().__init__(config)

        # Moving average parameters
        self.sma_short = self.indicators_config.get('sma_short', 20)
        self.sma_long = self.indicators_config.get('sma_long', 50)

        # Volume multiplier for confirmation
        self.volume_multiplier = 1.5

        logger.info(f"Breakout Strategy initialized - SMA({self.sma_short},{self.sma_long})")

    def add_indicators(self, data: pd.DataFrame) -> pd.DataFrame:
        """Add moving averages and volume indicators."""
        df = data.copy()

        # Moving averages
        df['sma_short'] = TechnicalIndicators.sma(df['close'], self.sma_short)
        df['sma_long'] = TechnicalIndicators.sma(df['close'], self.sma_long)

        # Volume average
        df['volume_avg'] = df['volume'].rolling(window=20).mean()

        # ADX for trend strength
        df['adx'] = TechnicalIndicators.adx(df['high'], df['low'], df['close'])

        return df

    def generate_signal(self, data: pd.DataFrame) -> str:
        """Generate trading signal based on breakouts."""
        if len(data) < self.sma_long + 1:
            return 'hold'

        current = data.iloc[-1]
        previous = data.iloc[-2]

        close = current['close']
        prev_close = previous['close']
        sma_short = current['sma_short']
        sma_long = current['sma_long']
        prev_sma_long = previous['sma_long']

        volume = current['volume']
        volume_avg = current['volume_avg']
        adx = current['adx']

        # Volume confirmation
        high_volume = volume > (volume_avg * self.volume_multiplier)

        # Trend strength confirmation (ADX > 25 indicates strong trend)
        strong_trend = adx > 25

        # BUY signal: Bullish breakout above resistance
        if (prev_close <= prev_sma_long and close > sma_long and
            sma_short > sma_long and high_volume and strong_trend):
            logger.debug(f"BUY: Breakout above ${sma_long:.2f}, "
                        f"Volume={volume:.0f} (avg={volume_avg:.0f}), ADX={adx:.2f}")
            return 'buy'

        # SELL signal: Bearish breakout below support
        elif (prev_close >= prev_sma_long and close < sma_long and
              sma_short < sma_long and high_volume and strong_trend):
            logger.debug(f"SELL: Breakdown below ${sma_long:.2f}, "
                        f"Volume={volume:.0f} (avg={volume_avg:.0f}), ADX={adx:.2f}")
            return 'sell'

        return 'hold'

    def should_exit(
        self,
        data: pd.DataFrame,
        entry_signal: str,
        entry_price: float
    ) -> tuple[bool, str]:
        """Exit when price crosses back below/above fast SMA."""
        if not self.validate_data(data):
            return False, ""

        data = self.add_indicators(data)

        if len(data) < 2:
            return False, ""

        current = data.iloc[-1]
        previous = data.iloc[-2]

        close = current['close']
        prev_close = previous['close']
        sma_short = current['sma_short']
        prev_sma_short = previous['sma_short']

        # Exit long: Price crosses below fast SMA
        if entry_signal == 'buy':
            if prev_close > prev_sma_short and close <= sma_short:
                return True, f"Price fell below SMA({self.sma_short})"

        # Exit short: Price crosses above fast SMA
        elif entry_signal == 'sell':
            if prev_close < prev_sma_short and close >= sma_short:
                return True, f"Price rose above SMA({self.sma_short})"

        return False, ""

    def get_signal_strength(self, data: pd.DataFrame) -> float:
        """Calculate signal strength based on volume and ADX."""
        if len(data) < 1:
            return 0.0

        current = data.iloc[-1]

        volume = current['volume']
        volume_avg = current['volume_avg']
        adx = current['adx']

        # Volume strength
        volume_strength = min((volume / volume_avg) / 2.0, 1.0)

        # Trend strength (ADX normalized)
        trend_strength = min(adx / 50.0, 1.0)

        # Combined strength
        strength = (volume_strength + trend_strength) / 2

        return min(strength, 1.0)
