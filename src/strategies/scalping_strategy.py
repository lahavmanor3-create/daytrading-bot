"""VWAP Scalping strategy combining VWAP, pattern recognition, and momentum."""

import pandas as pd
from typing import Dict
from .base_strategy import BaseStrategy
from ..indicators.technical_indicators import TechnicalIndicators
from ..indicators.pattern_recognition import PatternRecognition
import logging


logger = logging.getLogger(__name__)


class ScalpingStrategy(BaseStrategy):
    """
    Intraday scalping strategy using VWAP, EMA, Stochastic, and candlestick patterns.

    Entry signals:
    - BUY: Price pulls back to VWAP from above + bullish candlestick pattern +
           Stochastic oversold + EMA confirms uptrend
    - SELL: Price rejects VWAP from below + bearish candlestick pattern +
            Stochastic overbought + EMA confirms downtrend

    Designed for 1-5 minute timeframes with tight stops.
    """

    def __init__(self, config: Dict):
        """Initialize scalping strategy."""
        super().__init__(config)

        self.ema_fast = self.indicators_config.get('ema_fast', 9)
        self.ema_slow = self.indicators_config.get('ema_slow', 21)
        self.stoch_period = self.indicators_config.get('stoch_period', 14)
        self.stoch_oversold = self.indicators_config.get('stoch_oversold', 20)
        self.stoch_overbought = self.indicators_config.get('stoch_overbought', 80)
        self.rsi_period = self.indicators_config.get('rsi_period', 7)

        logger.info(
            f"Scalping Strategy initialized - EMA({self.ema_fast},{self.ema_slow}), "
            f"Stoch({self.stoch_period}), RSI({self.rsi_period})"
        )

    def add_indicators(self, data: pd.DataFrame) -> pd.DataFrame:
        """Add scalping indicators to data."""
        df = data.copy()

        # EMAs for trend
        df['ema_fast'] = TechnicalIndicators.ema(df['close'], self.ema_fast)
        df['ema_slow'] = TechnicalIndicators.ema(df['close'], self.ema_slow)

        # VWAP
        df['vwap'] = TechnicalIndicators.vwap(df['high'], df['low'], df['close'], df['volume'])

        # Stochastic
        df['stoch_k'], df['stoch_d'] = TechnicalIndicators.stochastic(
            df['high'], df['low'], df['close'], self.stoch_period
        )

        # RSI (short period for scalping)
        df['rsi'] = TechnicalIndicators.rsi(df['close'], self.rsi_period)

        # Candlestick patterns
        df['engulfing'] = PatternRecognition.engulfing(df)
        df['hammer'] = PatternRecognition.hammer(df)
        df['doji'] = PatternRecognition.doji(df)

        # Volume analysis
        df['vol_avg'] = df['volume'].rolling(window=20).mean()
        df['vol_ratio'] = df['volume'] / df['vol_avg']

        return df

    def generate_signal(self, data: pd.DataFrame) -> str:
        """Generate scalping signal."""
        if len(data) < 3:
            return 'hold'

        current = data.iloc[-1]
        prev = data.iloc[-2]

        price = current['close']
        vwap = current['vwap']
        ema_fast = current['ema_fast']
        ema_slow = current['ema_slow']
        stoch_k = current['stoch_k']
        rsi = current['rsi']

        # Skip if volume is too low
        if current['vol_ratio'] < 0.5:
            return 'hold'

        # Trend direction
        uptrend = ema_fast > ema_slow
        downtrend = ema_fast < ema_slow

        # VWAP proximity (within 0.2%)
        vwap_proximity = abs(price - vwap) / vwap < 0.002

        # BUY conditions
        bullish_pattern = current['engulfing'] == 1 or current['hammer']
        buy_conditions = (
            uptrend and
            (price >= vwap or vwap_proximity) and
            stoch_k < self.stoch_overbought and
            rsi < 65 and
            (bullish_pattern or (prev['close'] < prev['vwap'] and price > vwap))
        )

        # SELL conditions
        bearish_pattern = current['engulfing'] == -1
        sell_conditions = (
            downtrend and
            (price <= vwap or vwap_proximity) and
            stoch_k > self.stoch_oversold and
            rsi > 35 and
            (bearish_pattern or (prev['close'] > prev['vwap'] and price < vwap))
        )

        if buy_conditions:
            logger.debug(
                f"SCALP BUY: price={price:.2f}, vwap={vwap:.2f}, "
                f"stoch_k={stoch_k:.1f}, rsi={rsi:.1f}"
            )
            return 'buy'
        elif sell_conditions:
            logger.debug(
                f"SCALP SELL: price={price:.2f}, vwap={vwap:.2f}, "
                f"stoch_k={stoch_k:.1f}, rsi={rsi:.1f}"
            )
            return 'sell'

        return 'hold'

    def get_signal_strength(self, data: pd.DataFrame) -> float:
        """Calculate signal strength for scalping entry."""
        if len(data) < 1:
            return 0.0

        current = data.iloc[-1]
        strength = 0.0

        # Volume confirmation (higher volume = stronger signal)
        vol_ratio = current.get('vol_ratio', 1.0)
        if vol_ratio > 1.5:
            strength += 0.3
        elif vol_ratio > 1.0:
            strength += 0.15

        # Pattern strength
        if current.get('engulfing', 0) != 0:
            strength += 0.3
        if current.get('hammer', False):
            strength += 0.2

        # Stochastic extreme
        stoch_k = current.get('stoch_k', 50)
        if stoch_k < self.stoch_oversold or stoch_k > self.stoch_overbought:
            strength += 0.2

        return min(strength, 1.0)

    def should_exit(
        self,
        data: pd.DataFrame,
        entry_signal: str,
        entry_price: float
    ) -> tuple[bool, str]:
        """Scalping exit: tight targets, quick exits."""
        if not self.validate_data(data):
            return False, ""

        data = self.add_indicators(data)
        current = data.iloc[-1]
        price = current['close']
        vwap = current['vwap']

        # Quick scalping exits
        if entry_signal == 'buy':
            # Exit if price crosses below VWAP
            if price < vwap * 0.998:
                return True, "Price crossed below VWAP"
            # Exit if stochastic overbought
            if current['stoch_k'] > 85:
                return True, "Stochastic overbought exit"
        elif entry_signal == 'sell':
            if price > vwap * 1.002:
                return True, "Price crossed above VWAP"
            if current['stoch_k'] < 15:
                return True, "Stochastic oversold exit"

        # Also check base class signal reversal
        return super().should_exit(data, entry_signal, entry_price)
