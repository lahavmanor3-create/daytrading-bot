"""Tests for pattern recognition module."""

import pytest
import pandas as pd
import numpy as np
from src.indicators.pattern_recognition import PatternRecognition


@pytest.fixture
def bullish_engulfing_data():
    """Create data with a bullish engulfing pattern at the end."""
    data = {
        'open':  [100, 102, 101, 99, 98, 97.5, 96],
        'high':  [103, 103, 102, 100, 99, 98, 99],
        'low':   [99, 101, 99, 97, 96, 95, 95.5],
        'close': [102, 101, 99, 98, 97, 96, 98.5],
        'volume': [1e6] * 7,
    }
    return pd.DataFrame(data)


@pytest.fixture
def hammer_data():
    """Create data with a hammer candle at the end."""
    # Last candle: open=96.5, high=96.6, low=94.0, close=96.4
    # body=0.1, lower_shadow=2.4 (>=2*0.1), upper_shadow=0.1 (<=0.05? no)
    # Adjusted: open=96.5, high=96.55, low=94.0, close=96.4
    # body=0.1, lower=2.4, upper=0.15 <= 0.05 -> still fails
    # Need: body > 0, lower >= 2*body, upper <= 0.5*body
    # open=96.0, close=96.5, high=96.5, low=94.0
    # body=0.5, lower=96.0-94=2.0 >= 1.0, upper=96.5-96.5=0 <= 0.25
    data = {
        'open':  [100, 99, 98, 97, 96.0],
        'high':  [101, 100, 99, 98, 96.5],
        'low':   [99, 98, 97, 96, 94.0],
        'close': [99, 98, 97, 96, 96.5],
        'volume': [1e6] * 5,
    }
    return pd.DataFrame(data)


@pytest.fixture
def sample_ohlcv():
    """Generate sample OHLCV data for general tests."""
    np.random.seed(42)
    n = 100
    close = 100 + np.cumsum(np.random.randn(n) * 0.5)
    high = close + np.abs(np.random.randn(n) * 0.3)
    low = close - np.abs(np.random.randn(n) * 0.3)
    open_prices = close + np.random.randn(n) * 0.2
    volume = np.random.randint(100000, 1000000, n).astype(float)

    return pd.DataFrame({
        'open': open_prices,
        'high': high,
        'low': low,
        'close': close,
        'volume': volume,
    })


class TestDoji:
    def test_doji_detection(self):
        data = pd.DataFrame({
            'open': [100.0, 100.0],
            'high': [102.0, 102.0],
            'low': [98.0, 98.0],
            'close': [100.1, 100.0],
            'volume': [1e6, 1e6],
        })
        result = PatternRecognition.doji(data, threshold=0.05)
        assert result.iloc[0] is np.True_ or result.iloc[0] == True
        assert result.iloc[1] is np.True_ or result.iloc[1] == True

    def test_non_doji(self):
        data = pd.DataFrame({
            'open': [100.0],
            'high': [105.0],
            'low': [99.0],
            'close': [104.0],
            'volume': [1e6],
        })
        result = PatternRecognition.doji(data, threshold=0.05)
        assert result.iloc[0] == False


class TestHammer:
    def test_hammer_detection(self, hammer_data):
        result = PatternRecognition.hammer(hammer_data)
        # The last candle has a long lower shadow and small body
        assert result.iloc[-1] == True

    def test_no_hammer_on_bullish(self):
        data = pd.DataFrame({
            'open': [100.0],
            'high': [105.0],
            'low': [99.5],
            'close': [104.0],
            'volume': [1e6],
        })
        result = PatternRecognition.hammer(data)
        assert result.iloc[0] == False


class TestEngulfing:
    def test_bullish_engulfing(self, bullish_engulfing_data):
        result = PatternRecognition.engulfing(bullish_engulfing_data)
        # Last candle: prev was bearish (97.5 -> 96), current is bullish (96 -> 98.5)
        # current opens at 96 <= prev close 96 and closes at 98.5 >= prev open 97.5
        assert result.iloc[-1] == 1

    def test_bearish_engulfing(self):
        data = pd.DataFrame({
            'open':  [95, 96, 97, 99],
            'high':  [97, 98, 99, 100],
            'low':   [94, 95, 96, 95.5],
            'close': [96, 97, 98, 96],
            'volume': [1e6] * 4,
        })
        result = PatternRecognition.engulfing(data)
        # Last: prev bullish (97->98), current bearish (99->96)
        # current open 99 >= prev close 98, current close 96 <= prev open 97
        assert result.iloc[-1] == -1


class TestSupportResistance:
    def test_returns_levels(self, sample_ohlcv):
        levels = PatternRecognition.support_resistance(sample_ohlcv, lookback=10)
        assert 'support' in levels
        assert 'resistance' in levels
        assert isinstance(levels['support'], list)
        assert isinstance(levels['resistance'], list)


class TestVolumeSpike:
    def test_volume_spike_detection(self, sample_ohlcv):
        result = PatternRecognition.volume_spike(sample_ohlcv, period=20, multiplier=2.0)
        assert isinstance(result, pd.Series)
        assert len(result) == len(sample_ohlcv)


class TestPatternSignal:
    def test_get_pattern_signal_returns_valid(self, sample_ohlcv):
        signal, confidence = PatternRecognition.get_pattern_signal(sample_ohlcv)
        assert signal in ('buy', 'sell', 'hold')
        assert 0.0 <= confidence <= 1.0

    def test_insufficient_data(self):
        data = pd.DataFrame({
            'open': [100], 'high': [101], 'low': [99],
            'close': [100.5], 'volume': [1e6],
        })
        signal, confidence = PatternRecognition.get_pattern_signal(data)
        assert signal == 'hold'
        assert confidence == 0.0
