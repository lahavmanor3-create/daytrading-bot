"""Tests for performance tracker."""

import pytest
import os
import tempfile
import shutil
from datetime import datetime, timedelta
from src.analytics.performance_tracker import PerformanceTracker


@pytest.fixture
def tracker(tmp_path):
    """Create a performance tracker with temp directory."""
    t = PerformanceTracker(log_dir=str(tmp_path))
    t.set_initial_equity(10000.0)
    return t


@pytest.fixture
def tracker_with_trades(tracker):
    """Create a tracker pre-loaded with sample trades."""
    now = datetime.now()

    trades = [
        ('AAPL', 'buy', 10, 150.0, 155.0, 50.0),
        ('MSFT', 'buy', 5, 300.0, 295.0, -25.0),
        ('TSLA', 'buy', 8, 200.0, 210.0, 80.0),
        ('SPY', 'sell', 20, 450.0, 445.0, 100.0),
        ('QQQ', 'buy', 15, 380.0, 375.0, -75.0),
    ]

    for i, (sym, side, qty, entry, exit_p, pnl) in enumerate(trades):
        tracker.record_trade(
            symbol=sym, side=side, quantity=qty,
            entry_price=entry, exit_price=exit_p, pnl=pnl,
            entry_time=now - timedelta(hours=5-i),
            exit_time=now - timedelta(hours=4-i),
            strategy='momentum_rsi',
            exit_reason='Take profit' if pnl > 0 else 'Stop loss',
        )

    return tracker


class TestRecordTrade:
    def test_trade_recorded(self, tracker):
        now = datetime.now()
        tracker.record_trade(
            symbol='AAPL', side='buy', quantity=10,
            entry_price=150.0, exit_price=155.0, pnl=50.0,
            entry_time=now - timedelta(hours=1),
            exit_time=now,
            strategy='test', exit_reason='Take profit',
        )
        assert len(tracker.trades) == 1
        assert tracker.trades[0]['symbol'] == 'AAPL'
        assert tracker.trades[0]['pnl'] == 50.0

    def test_journal_file_created(self, tracker):
        now = datetime.now()
        tracker.record_trade(
            symbol='AAPL', side='buy', quantity=10,
            entry_price=150.0, exit_price=155.0, pnl=50.0,
            entry_time=now - timedelta(hours=1),
            exit_time=now,
            strategy='test', exit_reason='Take profit',
        )
        date_str = now.strftime('%Y-%m-%d')
        journal_file = os.path.join(tracker.log_dir, f"trades_{date_str}.jsonl")
        assert os.path.exists(journal_file)


class TestSessionStats:
    def test_empty_stats(self, tracker):
        stats = tracker.get_session_stats()
        assert stats['total_trades'] == 0
        assert stats['net_pnl'] == 0.0

    def test_stats_with_trades(self, tracker_with_trades):
        stats = tracker_with_trades.get_session_stats()
        assert stats['total_trades'] == 5
        assert stats['winning_trades'] == 3
        assert stats['losing_trades'] == 2
        assert stats['net_pnl'] == 130.0  # 50 - 25 + 80 + 100 - 75
        assert stats['win_rate'] == 60.0

    def test_profit_factor(self, tracker_with_trades):
        stats = tracker_with_trades.get_session_stats()
        # gross profit = 230, gross loss = 100
        assert abs(stats['profit_factor'] - 2.3) < 0.01


class TestDailyReport:
    def test_empty_report(self, tracker):
        report = tracker.get_daily_report()
        assert report['total_trades'] == 0

    def test_report_with_trades(self, tracker_with_trades):
        report = tracker_with_trades.get_daily_report()
        assert report['total_trades'] == 5
        assert 'symbol_breakdown' in report


class TestRiskAdjustedMetrics:
    def test_metrics_with_trades(self, tracker_with_trades):
        metrics = tracker_with_trades.get_risk_adjusted_metrics()
        assert 'sharpe_per_trade' in metrics
        assert 'sortino_per_trade' in metrics
        assert 'expectancy' in metrics
        assert 'max_consecutive_wins' in metrics
        assert metrics['max_consecutive_wins'] >= 1

    def test_metrics_insufficient_trades(self, tracker):
        metrics = tracker.get_risk_adjusted_metrics()
        assert metrics == {}


class TestSaveAndLoad:
    def test_save_report(self, tracker_with_trades):
        filename = tracker_with_trades.save_report()
        assert os.path.exists(filename)

    def test_load_trades(self, tracker_with_trades):
        date_str = datetime.now().strftime('%Y-%m-%d')
        loaded = tracker_with_trades.load_historical_trades(date_str)
        assert len(loaded) == 5

    def test_load_all_trades(self, tracker_with_trades):
        loaded = tracker_with_trades.load_historical_trades()
        assert len(loaded) == 5
