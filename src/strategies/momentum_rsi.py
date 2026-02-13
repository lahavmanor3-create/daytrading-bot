"""Momentum strategy using RSI and MACD."""

import pandas as pd
from typing import Dict
from .base_strategy import BaseStrategy
from ..indicators.technical_indicators import TechnicalIndicators
import logging


logger = logging.getLogger(__name__)


class MomentumRSIStrategy(BaseStrategy):
    """
    Momentum strategy using RSI and MACD indicators.

    Entry signals:
    - BUY: RSI oversold (<30) AND MACD bullish crossover
    - SELL: RSI overbought (>70) AND MACD bearish crossover

    Exit signals:
    - Exit long: RSI > 70 OR MACD bearish crossover
    - Exit short: RSI < 30 OR MACD bullish crossover
    """

    def __init__(self, config: Dict):
        """Initialize momentum RSI strategy."""
        super().__init__(config)

        # RSI parameters
        self.rsi_period = self.indicators_config.get('rsi_period', 14)
        self.rsi_oversold = self.indicators_config.get('rsi_oversold', 30)
        self.rsi_overbought = self.indicators_config.get('rsi_overbought', 70)

        # MACD parameters
        self.macd_fast = self.indicators_config.get('macd_fast', 12)
        self.macd_slow = self.indicators_config.get('macd_slow', 26)
        self.macd_signal = self.indicators_config.get('macd_signal', 9)

        logger.info(f"MomentumRSI Strategy initialized - RSI({self.rsi_period}), "
                   f"MACD({self.macd_fast},{self.macd_slow},{self.macd_signal})")

    def add_indicators(self, data: pd.DataFrame) -> pd.DataFrame:
        """Add RSI and MACD indicators to data."""
        df = data.copy()

        # RSI
        df['rsi'] = TechnicalIndicators.rsi(df['close'], self.rsi_period)

        # MACD
        macd, signal, hist = TechnicalIndicators.macd(
            df['close'],
            self.macd_fast,
            self.macd_slow,
            self.macd_signal
        )
        df['macd'] = macd
        df['macd_signal'] = signal
        df['macd_hist'] = hist

        return df

    def generate_signal(self, data: pd.DataFrame) -> str:
        """Generate trading signal based on RSI and MACD."""
        if len(data) < 2:
            return 'hold'

        # Get latest values
        current = data.iloc[-1]
        previous = data.iloc[-2]

        rsi = current['rsi']
        macd = current['macd']
        macd_signal = current['macd_signal']
        macd_hist = current['macd_hist']
        prev_macd_hist = previous['macd_hist']

        # Check for MACD crossovers
        bullish_crossover = prev_macd_hist < 0 and macd_hist > 0
        bearish_crossover = prev_macd_hist > 0 and macd_hist < 0

        # BUY signal: RSI oversold AND bullish MACD crossover
        if rsi < self.rsi_oversold and bullish_crossover:
            logger.debug(f"BUY: RSI={rsi:.2f}, MACD bullish crossover")
            return 'buy'

        # SELL signal: RSI overbought AND bearish MACD crossover
        elif rsi > self.rsi_overbought and bearish_crossover:
            logger.debug(f"SELL: RSI={rsi:.2f}, MACD bearish crossover")
            return 'sell'

        return 'hold'

    def get_signal_strength(self, data: pd.DataFrame) -> float:
        """Calculate signal strength based on RSI extreme and MACD histogram."""
        if len(data) < 1:
            return 0.0

        current = data.iloc[-1]
        rsi = current['rsi']
        macd_hist = abs(current['macd_hist'])

        # RSI strength (how far from neutral 50)
        rsi_strength = abs(rsi - 50) / 50

        # MACD strength (normalized)
        macd_strength = min(macd_hist / 2.0, 1.0)

        # Combined strength
        strength = (rsi_strength + macd_strength) / 2

        return min(strength, 1.0)
