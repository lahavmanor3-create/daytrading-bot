"""Tests for technical indicators."""

import pytest
import pandas as pd
import numpy as np
from src.indicators.technical_indicators import TechnicalIndicators


@pytest.fixture
def sample_prices():
    """Generate sample price series for testing."""
    np.random.seed(42)
    n = 100
    prices = 100 + np.cumsum(np.random.randn(n) * 0.5)
    return pd.Series(prices, name='close')


@pytest.fixture
def sample_ohlcv():
    """Generate sample OHLCV DataFrame."""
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


class TestSMA:
    def test_sma_length(self, sample_prices):
        result = TechnicalIndicators.sma(sample_prices, 20)
        assert len(result) == len(sample_prices)

    def test_sma_first_values_nan(self, sample_prices):
        result = TechnicalIndicators.sma(sample_prices, 20)
        assert result.iloc[:19].isna().all()
        assert not np.isnan(result.iloc[19])

    def test_sma_value(self, sample_prices):
        result = TechnicalIndicators.sma(sample_prices, 5)
        expected = sample_prices.iloc[:5].mean()
        assert abs(result.iloc[4] - expected) < 1e-10


class TestEMA:
    def test_ema_length(self, sample_prices):
        result = TechnicalIndicators.ema(sample_prices, 12)
        assert len(result) == len(sample_prices)

    def test_ema_no_nan_after_start(self, sample_prices):
        result = TechnicalIndicators.ema(sample_prices, 12)
        assert not result.iloc[12:].isna().any()


class TestRSI:
    def test_rsi_range(self, sample_prices):
        result = TechnicalIndicators.rsi(sample_prices, 14)
        valid = result.dropna()
        assert (valid >= 0).all() and (valid <= 100).all()

    def test_rsi_length(self, sample_prices):
        result = TechnicalIndicators.rsi(sample_prices, 14)
        assert len(result) == len(sample_prices)

    def test_rsi_overbought_on_uptrend(self):
        # Steadily rising prices should produce high RSI
        prices = pd.Series(np.linspace(100, 150, 50))
        result = TechnicalIndicators.rsi(prices, 14)
        assert result.iloc[-1] > 70


class TestMACD:
    def test_macd_returns_three_series(self, sample_prices):
        macd, signal, hist = TechnicalIndicators.macd(sample_prices)
        assert len(macd) == len(sample_prices)
        assert len(signal) == len(sample_prices)
        assert len(hist) == len(sample_prices)

    def test_macd_histogram_is_difference(self, sample_prices):
        macd, signal, hist = TechnicalIndicators.macd(sample_prices)
        valid_idx = ~(macd.isna() | signal.isna())
        diff = (macd[valid_idx] - signal[valid_idx]) - hist[valid_idx]
        assert (diff.abs() < 1e-10).all()


class TestBollingerBands:
    def test_bollinger_returns_three(self, sample_prices):
        upper, middle, lower = TechnicalIndicators.bollinger_bands(sample_prices, 20)
        assert len(upper) == len(sample_prices)
        assert len(middle) == len(sample_prices)
        assert len(lower) == len(sample_prices)

    def test_bollinger_order(self, sample_prices):
        upper, middle, lower = TechnicalIndicators.bollinger_bands(sample_prices, 20)
        valid = ~(upper.isna() | middle.isna() | lower.isna())
        assert (upper[valid] >= middle[valid]).all()
        assert (middle[valid] >= lower[valid]).all()


class TestATR:
    def test_atr_positive(self, sample_ohlcv):
        result = TechnicalIndicators.atr(
            sample_ohlcv['high'], sample_ohlcv['low'], sample_ohlcv['close'], 14
        )
        valid = result.dropna()
        assert (valid >= 0).all()


class TestStochastic:
    def test_stochastic_range(self, sample_ohlcv):
        k, d = TechnicalIndicators.stochastic(
            sample_ohlcv['high'], sample_ohlcv['low'], sample_ohlcv['close']
        )
        valid_k = k.dropna()
        assert (valid_k >= 0).all() and (valid_k <= 100).all()


class TestVWAP:
    def test_vwap_in_range(self, sample_ohlcv):
        result = TechnicalIndicators.vwap(
            sample_ohlcv['high'], sample_ohlcv['low'],
            sample_ohlcv['close'], sample_ohlcv['volume']
        )
        # VWAP should be between overall low and high
        assert result.iloc[-1] >= sample_ohlcv['low'].min() * 0.9
        assert result.iloc[-1] <= sample_ohlcv['high'].max() * 1.1
