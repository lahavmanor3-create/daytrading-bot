"""Candlestick and chart pattern recognition."""

import pandas as pd
import numpy as np
from typing import Dict, List, Tuple
import logging

logger = logging.getLogger(__name__)


class PatternRecognition:
    """Detect candlestick and chart patterns in price data."""

    # --- Candlestick Patterns ---

    @staticmethod
    def doji(data: pd.DataFrame, threshold: float = 0.05) -> pd.Series:
        """
        Detect Doji candles (open ~= close).

        Args:
            data: DataFrame with open, high, low, close
            threshold: Max body-to-range ratio to qualify

        Returns:
            Boolean Series (True where doji detected)
        """
        body = abs(data['close'] - data['open'])
        full_range = data['high'] - data['low']
        ratio = body / full_range.replace(0, np.nan)
        return ratio.fillna(0) <= threshold

    @staticmethod
    def hammer(data: pd.DataFrame) -> pd.Series:
        """
        Detect Hammer patterns (bullish reversal at bottom of downtrend).
        Small body at top, long lower shadow (2x+ body), tiny upper shadow.
        """
        body = abs(data['close'] - data['open'])
        full_range = data['high'] - data['low']
        upper_shadow = data['high'] - data[['open', 'close']].max(axis=1)
        lower_shadow = data[['open', 'close']].min(axis=1) - data['low']

        is_hammer = (
            (lower_shadow >= 2 * body) &
            (upper_shadow <= body * 0.5) &
            (body > 0) &
            (full_range > 0)
        )
        return is_hammer

    @staticmethod
    def inverted_hammer(data: pd.DataFrame) -> pd.Series:
        """
        Detect Inverted Hammer (bullish reversal).
        Small body at bottom, long upper shadow, tiny lower shadow.
        """
        body = abs(data['close'] - data['open'])
        upper_shadow = data['high'] - data[['open', 'close']].max(axis=1)
        lower_shadow = data[['open', 'close']].min(axis=1) - data['low']

        is_inverted = (
            (upper_shadow >= 2 * body) &
            (lower_shadow <= body * 0.5) &
            (body > 0)
        )
        return is_inverted

    @staticmethod
    def engulfing(data: pd.DataFrame) -> pd.Series:
        """
        Detect Engulfing patterns.

        Returns:
            Series: 1 for bullish engulfing, -1 for bearish engulfing, 0 otherwise
        """
        result = pd.Series(0, index=data.index)

        prev_open = data['open'].shift(1)
        prev_close = data['close'].shift(1)
        curr_open = data['open']
        curr_close = data['close']

        # Bullish engulfing: prev bearish, current bullish, current engulfs prev
        bullish = (
            (prev_close < prev_open) &  # Previous bearish
            (curr_close > curr_open) &   # Current bullish
            (curr_open <= prev_close) &  # Current opens at/below prev close
            (curr_close >= prev_open)    # Current closes at/above prev open
        )

        # Bearish engulfing: prev bullish, current bearish, current engulfs prev
        bearish = (
            (prev_close > prev_open) &   # Previous bullish
            (curr_close < curr_open) &    # Current bearish
            (curr_open >= prev_close) &   # Current opens at/above prev close
            (curr_close <= prev_open)     # Current closes at/below prev open
        )

        result[bullish] = 1
        result[bearish] = -1
        return result

    @staticmethod
    def morning_star(data: pd.DataFrame) -> pd.Series:
        """
        Detect Morning Star (3-candle bullish reversal).
        1. Large bearish candle
        2. Small body (gap down)
        3. Large bullish candle closing into candle 1's body
        """
        result = pd.Series(False, index=data.index)

        for i in range(2, len(data)):
            c1_open, c1_close = data['open'].iloc[i-2], data['close'].iloc[i-2]
            c2_open, c2_close = data['open'].iloc[i-1], data['close'].iloc[i-1]
            c3_open, c3_close = data['open'].iloc[i], data['close'].iloc[i]

            c1_body = abs(c1_close - c1_open)
            c2_body = abs(c2_close - c2_open)
            c3_body = abs(c3_close - c3_open)
            c1_range = data['high'].iloc[i-2] - data['low'].iloc[i-2]

            if c1_range == 0:
                continue

            # Candle 1: large bearish
            # Candle 2: small body
            # Candle 3: large bullish, closes above midpoint of candle 1
            c1_midpoint = (c1_open + c1_close) / 2

            if (c1_close < c1_open and               # Bearish candle 1
                c1_body / c1_range > 0.5 and          # Large body
                c2_body < c1_body * 0.3 and           # Small middle candle
                c3_close > c3_open and                # Bullish candle 3
                c3_close > c1_midpoint):              # Closes above midpoint
                result.iloc[i] = True

        return result

    @staticmethod
    def evening_star(data: pd.DataFrame) -> pd.Series:
        """
        Detect Evening Star (3-candle bearish reversal).
        Opposite of Morning Star.
        """
        result = pd.Series(False, index=data.index)

        for i in range(2, len(data)):
            c1_open, c1_close = data['open'].iloc[i-2], data['close'].iloc[i-2]
            c2_open, c2_close = data['open'].iloc[i-1], data['close'].iloc[i-1]
            c3_open, c3_close = data['open'].iloc[i], data['close'].iloc[i]

            c1_body = abs(c1_close - c1_open)
            c2_body = abs(c2_close - c2_open)
            c1_range = data['high'].iloc[i-2] - data['low'].iloc[i-2]

            if c1_range == 0:
                continue

            c1_midpoint = (c1_open + c1_close) / 2

            if (c1_close > c1_open and                # Bullish candle 1
                c1_body / c1_range > 0.5 and          # Large body
                c2_body < c1_body * 0.3 and           # Small middle candle
                c3_close < c3_open and                # Bearish candle 3
                c3_close < c1_midpoint):              # Closes below midpoint
                result.iloc[i] = True

        return result

    @staticmethod
    def three_white_soldiers(data: pd.DataFrame) -> pd.Series:
        """Detect Three White Soldiers (strong bullish continuation)."""
        result = pd.Series(False, index=data.index)

        for i in range(2, len(data)):
            c1 = data.iloc[i-2]
            c2 = data.iloc[i-1]
            c3 = data.iloc[i]

            all_bullish = (
                c1['close'] > c1['open'] and
                c2['close'] > c2['open'] and
                c3['close'] > c3['open']
            )

            higher_closes = (
                c2['close'] > c1['close'] and
                c3['close'] > c2['close']
            )

            # Each opens within previous body
            opens_within = (
                c2['open'] >= c1['open'] and c2['open'] <= c1['close'] and
                c3['open'] >= c2['open'] and c3['open'] <= c2['close']
            )

            if all_bullish and higher_closes and opens_within:
                result.iloc[i] = True

        return result

    @staticmethod
    def three_black_crows(data: pd.DataFrame) -> pd.Series:
        """Detect Three Black Crows (strong bearish continuation)."""
        result = pd.Series(False, index=data.index)

        for i in range(2, len(data)):
            c1 = data.iloc[i-2]
            c2 = data.iloc[i-1]
            c3 = data.iloc[i]

            all_bearish = (
                c1['close'] < c1['open'] and
                c2['close'] < c2['open'] and
                c3['close'] < c3['open']
            )

            lower_closes = (
                c2['close'] < c1['close'] and
                c3['close'] < c2['close']
            )

            opens_within = (
                c2['open'] <= c1['open'] and c2['open'] >= c1['close'] and
                c3['open'] <= c2['open'] and c3['open'] >= c2['close']
            )

            if all_bearish and lower_closes and opens_within:
                result.iloc[i] = True

        return result

    # --- Chart Patterns ---

    @staticmethod
    def support_resistance(data: pd.DataFrame, lookback: int = 20, tolerance: float = 0.02) -> Dict:
        """
        Identify support and resistance levels.

        Args:
            data: DataFrame with OHLCV data
            lookback: Number of bars to look back
            tolerance: Price tolerance for grouping levels (2% default)

        Returns:
            Dict with 'support' and 'resistance' level lists
        """
        highs = data['high'].rolling(window=lookback, center=True).max()
        lows = data['low'].rolling(window=lookback, center=True).min()

        # Find local peaks (resistance) and troughs (support)
        resistance_levels = []
        support_levels = []

        for i in range(lookback, len(data) - lookback):
            # Local high
            if data['high'].iloc[i] == highs.iloc[i]:
                resistance_levels.append(data['high'].iloc[i])
            # Local low
            if data['low'].iloc[i] == lows.iloc[i]:
                support_levels.append(data['low'].iloc[i])

        # Cluster nearby levels
        resistance_levels = PatternRecognition._cluster_levels(resistance_levels, tolerance)
        support_levels = PatternRecognition._cluster_levels(support_levels, tolerance)

        return {
            'support': sorted(support_levels),
            'resistance': sorted(resistance_levels)
        }

    @staticmethod
    def _cluster_levels(levels: List[float], tolerance: float) -> List[float]:
        """Group nearby price levels into clusters."""
        if not levels:
            return []

        levels = sorted(levels)
        clusters = [[levels[0]]]

        for level in levels[1:]:
            if abs(level - clusters[-1][-1]) / clusters[-1][-1] <= tolerance:
                clusters[-1].append(level)
            else:
                clusters.append([level])

        return [np.mean(cluster) for cluster in clusters]

    @staticmethod
    def double_top(data: pd.DataFrame, lookback: int = 30, tolerance: float = 0.02) -> pd.Series:
        """
        Detect Double Top pattern (bearish reversal).
        Two peaks at approximately the same level with a trough between.
        """
        result = pd.Series(False, index=data.index)

        for i in range(lookback * 2, len(data)):
            window = data.iloc[i - lookback * 2:i + 1]
            highs = window['high']

            # Find two highest peaks
            peak_indices = []
            for j in range(2, len(highs) - 2):
                if (highs.iloc[j] > highs.iloc[j-1] and
                    highs.iloc[j] > highs.iloc[j-2] and
                    highs.iloc[j] > highs.iloc[j+1] and
                    highs.iloc[j] > highs.iloc[j+2]):
                    peak_indices.append(j)

            if len(peak_indices) >= 2:
                p1 = highs.iloc[peak_indices[-2]]
                p2 = highs.iloc[peak_indices[-1]]

                # Peaks at similar levels
                if abs(p1 - p2) / p1 <= tolerance:
                    # Trough between peaks is lower
                    trough = highs.iloc[peak_indices[-2]:peak_indices[-1]].min()
                    if trough < min(p1, p2) * (1 - tolerance):
                        # Current price breaking below trough (confirmation)
                        if data['close'].iloc[i] < trough:
                            result.iloc[i] = True

        return result

    @staticmethod
    def double_bottom(data: pd.DataFrame, lookback: int = 30, tolerance: float = 0.02) -> pd.Series:
        """
        Detect Double Bottom pattern (bullish reversal).
        Two troughs at approximately the same level with a peak between.
        """
        result = pd.Series(False, index=data.index)

        for i in range(lookback * 2, len(data)):
            window = data.iloc[i - lookback * 2:i + 1]
            lows = window['low']

            # Find two lowest troughs
            trough_indices = []
            for j in range(2, len(lows) - 2):
                if (lows.iloc[j] < lows.iloc[j-1] and
                    lows.iloc[j] < lows.iloc[j-2] and
                    lows.iloc[j] < lows.iloc[j+1] and
                    lows.iloc[j] < lows.iloc[j+2]):
                    trough_indices.append(j)

            if len(trough_indices) >= 2:
                t1 = lows.iloc[trough_indices[-2]]
                t2 = lows.iloc[trough_indices[-1]]

                if abs(t1 - t2) / t1 <= tolerance:
                    peak = lows.iloc[trough_indices[-2]:trough_indices[-1]].max()
                    if peak > max(t1, t2) * (1 + tolerance):
                        if data['close'].iloc[i] > peak:
                            result.iloc[i] = True

        return result

    @staticmethod
    def trend_detection(data: pd.DataFrame, period: int = 20) -> pd.Series:
        """
        Detect trend direction using linear regression slope.

        Returns:
            Series: 1 for uptrend, -1 for downtrend, 0 for sideways
        """
        from scipy import stats

        result = pd.Series(0, index=data.index)

        for i in range(period, len(data)):
            window = data['close'].iloc[i - period:i + 1]
            x = np.arange(len(window))
            slope, _, r_value, _, _ = stats.linregress(x, window)

            r_squared = r_value ** 2
            normalized_slope = slope / window.mean()

            if r_squared > 0.5:  # Strong trend
                if normalized_slope > 0.001:
                    result.iloc[i] = 1   # Uptrend
                elif normalized_slope < -0.001:
                    result.iloc[i] = -1  # Downtrend

        return result

    @staticmethod
    def volume_spike(data: pd.DataFrame, period: int = 20, multiplier: float = 2.0) -> pd.Series:
        """
        Detect volume spikes (volume significantly above average).

        Args:
            data: DataFrame with volume column
            period: Average volume lookback period
            multiplier: How many times above average to flag

        Returns:
            Boolean Series (True where volume spike detected)
        """
        avg_volume = data['volume'].rolling(window=period).mean()
        return data['volume'] > (avg_volume * multiplier)

    @staticmethod
    def detect_all_patterns(data: pd.DataFrame) -> Dict[str, pd.Series]:
        """
        Run all pattern detections on the data.

        Returns:
            Dictionary mapping pattern names to their detection Series
        """
        patterns = {}

        patterns['doji'] = PatternRecognition.doji(data)
        patterns['hammer'] = PatternRecognition.hammer(data)
        patterns['inverted_hammer'] = PatternRecognition.inverted_hammer(data)
        patterns['engulfing'] = PatternRecognition.engulfing(data)
        patterns['morning_star'] = PatternRecognition.morning_star(data)
        patterns['evening_star'] = PatternRecognition.evening_star(data)
        patterns['three_white_soldiers'] = PatternRecognition.three_white_soldiers(data)
        patterns['three_black_crows'] = PatternRecognition.three_black_crows(data)
        patterns['volume_spike'] = PatternRecognition.volume_spike(data)

        return patterns

    @staticmethod
    def get_pattern_signal(data: pd.DataFrame) -> Tuple[str, float]:
        """
        Aggregate pattern signals into a single trading signal.

        Returns:
            Tuple of (signal, confidence) where signal is 'buy', 'sell', or 'hold'
        """
        if len(data) < 5:
            return 'hold', 0.0

        patterns = PatternRecognition.detect_all_patterns(data)

        bullish_score = 0.0
        bearish_score = 0.0

        # Latest bar pattern signals
        idx = -1

        if patterns['hammer'].iloc[idx]:
            bullish_score += 0.3
        if patterns['inverted_hammer'].iloc[idx]:
            bullish_score += 0.2
        if patterns['engulfing'].iloc[idx] == 1:
            bullish_score += 0.4
        if patterns['morning_star'].iloc[idx]:
            bullish_score += 0.5
        if patterns['three_white_soldiers'].iloc[idx]:
            bullish_score += 0.5

        if patterns['engulfing'].iloc[idx] == -1:
            bearish_score += 0.4
        if patterns['evening_star'].iloc[idx]:
            bearish_score += 0.5
        if patterns['three_black_crows'].iloc[idx]:
            bearish_score += 0.5

        # Doji increases uncertainty
        if patterns['doji'].iloc[idx]:
            bullish_score *= 0.7
            bearish_score *= 0.7

        # Volume spike amplifies signals
        if patterns['volume_spike'].iloc[idx]:
            bullish_score *= 1.5
            bearish_score *= 1.5

        if bullish_score > bearish_score and bullish_score >= 0.3:
            return 'buy', min(bullish_score, 1.0)
        elif bearish_score > bullish_score and bearish_score >= 0.3:
            return 'sell', min(bearish_score, 1.0)
        else:
            return 'hold', 0.0
