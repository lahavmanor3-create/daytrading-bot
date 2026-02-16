"""Tests for the backtesting engine."""

import pytest
import pandas as pd
import numpy as np
from src.strategies.momentum_rsi import MomentumRSIStrategy
from src.risk.risk_manager import RiskManager
from src.backtesting.backtest_engine import BacktestEngine


@pytest.fixture
def strategy():
    """Create a test strategy."""
    config = {
        'name': 'momentum_rsi',
        'indicators': {
            'rsi_period': 14,
            'rsi_oversold': 30,
            'rsi_overbought': 70,
            'macd_fast': 12,
            'macd_slow': 26,
            'macd_signal': 9,
        }
    }
    return MomentumRSIStrategy(config)


@pytest.fixture
def risk_manager():
    """Create a test risk manager."""
    config = {
        'stop_loss_pct': 0.02,
        'take_profit_pct': 0.04,
        'max_daily_loss': 500,
        'max_positions': 5,
        'max_position_size': 5000,
        'max_portfolio_risk': 0.02,
    }
    return RiskManager(config)


@pytest.fixture
def backtest_engine(strategy, risk_manager):
    """Create a backtest engine."""
    return BacktestEngine(
        strategy=strategy,
        risk_manager=risk_manager,
        initial_capital=10000,
        commission=0.001,
    )


@pytest.fixture
def sample_data():
    """Generate sample market data for backtesting."""
    np.random.seed(42)
    n = 200
    dates = pd.date_range('2023-01-01', periods=n, freq='5min')

    # Create trending data with some mean reversion
    trend = np.linspace(0, 10, n)
    noise = np.cumsum(np.random.randn(n) * 0.3)
    close = 100 + trend + noise

    high = close + np.abs(np.random.randn(n) * 0.5)
    low = close - np.abs(np.random.randn(n) * 0.5)
    open_prices = close + np.random.randn(n) * 0.2
    volume = np.random.randint(100000, 1000000, n).astype(float)

    return pd.DataFrame({
        'open': open_prices,
        'high': high,
        'low': low,
        'close': close,
        'volume': volume,
    }, index=dates)


class TestBacktestEngine:
    def test_reset(self, backtest_engine):
        backtest_engine.capital = 5000
        backtest_engine.trades.append({'test': True})
        backtest_engine.reset()
        assert backtest_engine.capital == 10000
        assert len(backtest_engine.trades) == 0
        assert len(backtest_engine.positions) == 0

    def test_run_returns_metrics(self, backtest_engine, sample_data):
        results = backtest_engine.run(sample_data, 'TEST')
        assert 'total_trades' in results
        assert 'win_rate' in results
        assert 'total_return' in results
        assert 'final_equity' in results
        assert 'max_drawdown' in results
        assert 'sharpe_ratio' in results
        assert 'profit_factor' in results

    def test_equity_curve_populated(self, backtest_engine, sample_data):
        backtest_engine.run(sample_data, 'TEST')
        assert len(backtest_engine.equity_curve) > 0

    def test_no_negative_equity(self, backtest_engine, sample_data):
        backtest_engine.run(sample_data, 'TEST')
        for point in backtest_engine.equity_curve:
            assert point['equity'] > 0

    def test_commission_applied(self, backtest_engine, sample_data):
        # Run with commission
        results_with = backtest_engine.run(sample_data, 'TEST')

        # Run without commission
        backtest_engine.commission = 0.0
        results_without = backtest_engine.run(sample_data, 'TEST')

        # If trades were made, commission should reduce returns
        if results_with['total_trades'] > 0 and results_without['total_trades'] > 0:
            assert results_with['final_equity'] <= results_without['final_equity']

    def test_empty_data(self, backtest_engine):
        empty = pd.DataFrame(columns=['open', 'high', 'low', 'close', 'volume'])
        results = backtest_engine.run(empty, 'TEST')
        assert results['total_trades'] == 0

    def test_metrics_consistency(self, backtest_engine, sample_data):
        results = backtest_engine.run(sample_data, 'TEST')
        assert results['winning_trades'] + results['losing_trades'] <= results['total_trades']
        assert results['max_drawdown'] >= 0
