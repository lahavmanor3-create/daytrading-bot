"""Tests for trading strategies."""

import pytest
import pandas as pd
import numpy as np
from src.strategies.momentum_rsi import MomentumRSIStrategy
from src.strategies.mean_reversion import MeanReversionStrategy
from src.strategies.breakout_strategy import BreakoutStrategy
from src.strategies.scalping_strategy import ScalpingStrategy


@pytest.fixture
def default_config():
    """Default strategy config."""
    return {
        'name': 'test',
        'indicators': {
            'rsi_period': 14,
            'rsi_oversold': 30,
            'rsi_overbought': 70,
            'macd_fast': 12,
            'macd_slow': 26,
            'macd_signal': 9,
            'sma_short': 20,
            'sma_long': 50,
            'bollinger_period': 20,
            'bollinger_std': 2,
            'ema_fast': 9,
            'ema_slow': 21,
            'stoch_period': 14,
            'stoch_oversold': 20,
            'stoch_overbought': 80,
        }
    }


@pytest.fixture
def sample_data():
    """Generate sample OHLCV data."""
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


class TestMomentumRSIStrategy:
    def test_add_indicators(self, default_config, sample_data):
        strategy = MomentumRSIStrategy(default_config)
        result = strategy.add_indicators(sample_data)
        assert 'rsi' in result.columns
        assert 'macd' in result.columns
        assert 'macd_signal' in result.columns
        assert 'macd_hist' in result.columns

    def test_generate_signal_valid(self, default_config, sample_data):
        strategy = MomentumRSIStrategy(default_config)
        data = strategy.add_indicators(sample_data)
        signal = strategy.generate_signal(data)
        assert signal in ('buy', 'sell', 'hold')

    def test_should_enter(self, default_config, sample_data):
        strategy = MomentumRSIStrategy(default_config)
        should, signal, confidence = strategy.should_enter(sample_data, 'TEST')
        assert isinstance(should, bool)
        assert signal in ('buy', 'sell', 'hold')
        assert 0.0 <= confidence <= 1.0


class TestMeanReversionStrategy:
    def test_add_indicators(self, default_config, sample_data):
        strategy = MeanReversionStrategy(default_config)
        result = strategy.add_indicators(sample_data)
        assert 'bb_upper' in result.columns
        assert 'bb_middle' in result.columns
        assert 'bb_lower' in result.columns
        assert 'rsi' in result.columns

    def test_generate_signal(self, default_config, sample_data):
        strategy = MeanReversionStrategy(default_config)
        data = strategy.add_indicators(sample_data)
        signal = strategy.generate_signal(data)
        assert signal in ('buy', 'sell', 'hold')


class TestBreakoutStrategy:
    def test_add_indicators(self, default_config, sample_data):
        strategy = BreakoutStrategy(default_config)
        result = strategy.add_indicators(sample_data)
        assert 'sma_short' in result.columns
        assert 'sma_long' in result.columns
        assert 'adx' in result.columns

    def test_generate_signal(self, default_config, sample_data):
        strategy = BreakoutStrategy(default_config)
        data = strategy.add_indicators(sample_data)
        signal = strategy.generate_signal(data)
        assert signal in ('buy', 'sell', 'hold')


class TestScalpingStrategy:
    def test_add_indicators(self, default_config, sample_data):
        strategy = ScalpingStrategy(default_config)
        result = strategy.add_indicators(sample_data)
        assert 'ema_fast' in result.columns
        assert 'ema_slow' in result.columns
        assert 'vwap' in result.columns
        assert 'stoch_k' in result.columns
        assert 'stoch_d' in result.columns
        assert 'rsi' in result.columns
        assert 'engulfing' in result.columns

    def test_generate_signal(self, default_config, sample_data):
        strategy = ScalpingStrategy(default_config)
        data = strategy.add_indicators(sample_data)
        signal = strategy.generate_signal(data)
        assert signal in ('buy', 'sell', 'hold')

    def test_should_exit(self, default_config, sample_data):
        strategy = ScalpingStrategy(default_config)
        should_exit, reason = strategy.should_exit(sample_data, 'buy', 100.0)
        assert isinstance(should_exit, bool)
        assert isinstance(reason, str)


class TestValidateData:
    def test_valid_data(self, default_config, sample_data):
        strategy = MomentumRSIStrategy(default_config)
        assert strategy.validate_data(sample_data)

    def test_missing_column(self, default_config):
        strategy = MomentumRSIStrategy(default_config)
        data = pd.DataFrame({'open': [1, 2], 'high': [2, 3]})
        assert not strategy.validate_data(data)

    def test_insufficient_data(self, default_config):
        strategy = MomentumRSIStrategy(default_config)
        data = pd.DataFrame({
            'open': [1], 'high': [2], 'low': [0.5],
            'close': [1.5], 'volume': [1000],
        })
        assert not strategy.validate_data(data)
