"""Mean reversion strategy using Bollinger Bands."""

import pandas as pd
from typing import Dict
from .base_strategy import BaseStrategy
from ..indicators.technical_indicators import TechnicalIndicators
import logging


logger = logging.getLogger(__name__)


class MeanReversionStrategy(BaseStrategy):
    """
    Mean reversion strategy using Bollinger Bands.

    Entry signals:
    - BUY: Price touches or crosses below lower Bollinger Band
    - SELL: Price touches or crosses above upper Bollinger Band

    Exit signals:
    - Exit long: Price crosses above middle band
    - Exit short: Price crosses below middle band
    """

    def __init__(self, config: Dict):
        """Initialize mean reversion strategy."""
        super().__init__(config)

        # Bollinger Bands parameters
        self.bb_period = self.indicators_config.get('bollinger_period', 20)
        self.bb_std = self.indicators_config.get('bollinger_std', 2)

        # RSI for confirmation
        self.rsi_period = self.indicators_config.get('rsi_period', 14)
        self.rsi_oversold = self.indicators_config.get('rsi_oversold', 30)
        self.rsi_overbought = self.indicators_config.get('rsi_overbought', 70)

        logger.info(f"MeanReversion Strategy initialized - BB({self.bb_period},{self.bb_std})")

    def add_indicators(self, data: pd.DataFrame) -> pd.DataFrame:
        """Add Bollinger Bands and RSI indicators."""
        df = data.copy()

        # Bollinger Bands
        upper, middle, lower = TechnicalIndicators.bollinger_bands(
            df['close'],
            self.bb_period,
            self.bb_std
        )
        df['bb_upper'] = upper
        df['bb_middle'] = middle
        df['bb_lower'] = lower

        # RSI for confirmation
        df['rsi'] = TechnicalIndicators.rsi(df['close'], self.rsi_period)

        # Calculate bandwidth (volatility measure)
        df['bb_width'] = (df['bb_upper'] - df['bb_lower']) / df['bb_middle']

        return df

    def generate_signal(self, data: pd.DataFrame) -> str:
        """Generate trading signal based on Bollinger Bands."""
        if len(data) < 2:
            return 'hold'

        current = data.iloc[-1]
        previous = data.iloc[-2]

        close = current['close']
        prev_close = previous['close']
        bb_upper = current['bb_upper']
        bb_lower = current['bb_lower']
        bb_middle = current['bb_middle']
        rsi = current['rsi']

        # BUY signal: Price crosses below lower band + RSI oversold
        if prev_close > previous['bb_lower'] and close <= bb_lower and rsi < self.rsi_oversold:
            logger.debug(f"BUY: Price=${close:.2f} crossed below BB lower=${bb_lower:.2f}, RSI={rsi:.2f}")
            return 'buy'

        # SELL signal: Price crosses above upper band + RSI overbought
        elif prev_close < previous['bb_upper'] and close >= bb_upper and rsi > self.rsi_overbought:
            logger.debug(f"SELL: Price=${close:.2f} crossed above BB upper=${bb_upper:.2f}, RSI={rsi:.2f}")
            return 'sell'

        return 'hold'

    def should_exit(
        self,
        data: pd.DataFrame,
        entry_signal: str,
        entry_price: float
    ) -> tuple[bool, str]:
        """Exit when price returns to middle band."""
        if not self.validate_data(data):
            return False, ""

        data = self.add_indicators(data)

        if len(data) < 2:
            return False, ""

        current = data.iloc[-1]
        previous = data.iloc[-2]

        close = current['close']
        prev_close = previous['close']
        bb_middle = current['bb_middle']

        # Exit long: Price crosses above middle band
        if entry_signal == 'buy':
            if prev_close < previous['bb_middle'] and close >= bb_middle:
                return True, "Price returned to middle band (mean reversion complete)"

        # Exit short: Price crosses below middle band
        elif entry_signal == 'sell':
            if prev_close > previous['bb_middle'] and close <= bb_middle:
                return True, "Price returned to middle band (mean reversion complete)"

        return False, ""

    def get_signal_strength(self, data: pd.DataFrame) -> float:
        """Calculate signal strength based on distance from bands."""
        if len(data) < 1:
            return 0.0

        current = data.iloc[-1]
        close = current['close']
        bb_upper = current['bb_upper']
        bb_lower = current['bb_lower']
        bb_middle = current['bb_middle']

        # Calculate distance from middle band (normalized)
        band_width = bb_upper - bb_lower
        if band_width == 0:
            return 0.0

        distance_from_middle = abs(close - bb_middle)
        strength = (distance_from_middle / (band_width / 2))

        return min(strength, 1.0)
