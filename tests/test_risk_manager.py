"""Tests for risk manager."""

import pytest
from src.risk.risk_manager import RiskManager


@pytest.fixture
def risk_manager():
    """Create a risk manager with default config."""
    config = {
        'stop_loss_pct': 0.02,
        'take_profit_pct': 0.04,
        'max_daily_loss': 500,
        'max_positions': 5,
        'max_position_size': 1000,
        'max_portfolio_risk': 0.02,
    }
    return RiskManager(config)


class TestPositionSizing:
    def test_calculate_position_size(self, risk_manager):
        # $10k account, $100 stock, $98 stop loss => risk per share = $2
        # max risk = $10000 * 0.02 = $200 => 200 / 2 = 100 shares
        # but max position = $1000 / $100 = 10 shares
        shares = risk_manager.calculate_position_size(10000, 100.0, 98.0)
        assert shares == 10  # capped by max_position_size

    def test_position_size_without_stop_loss(self, risk_manager):
        shares = risk_manager.calculate_position_size(10000, 50.0)
        # max_position_size / price = 1000 / 50 = 20
        assert shares == 20

    def test_zero_risk_per_share(self, risk_manager):
        # Same entry and stop loss => 0 risk per share
        shares = risk_manager.calculate_position_size(10000, 100.0, 100.0)
        assert shares == 0


class TestStopLossAndTakeProfit:
    def test_stop_loss_buy(self, risk_manager):
        sl = risk_manager.calculate_stop_loss(100.0, 'buy')
        assert sl == 98.0  # 100 * (1 - 0.02)

    def test_stop_loss_sell(self, risk_manager):
        sl = risk_manager.calculate_stop_loss(100.0, 'sell')
        assert sl == 102.0  # 100 * (1 + 0.02)

    def test_take_profit_buy(self, risk_manager):
        tp = risk_manager.calculate_take_profit(100.0, 'buy')
        assert tp == 104.0  # 100 * (1 + 0.04)

    def test_take_profit_sell(self, risk_manager):
        tp = risk_manager.calculate_take_profit(100.0, 'sell')
        assert tp == 96.0  # 100 * (1 - 0.04)


class TestShouldClosePosition:
    def test_stop_loss_hit_long(self, risk_manager):
        should_close, reason = risk_manager.should_close_position(100.0, 97.0, 'buy')
        assert should_close
        assert 'Stop loss' in reason

    def test_take_profit_hit_long(self, risk_manager):
        should_close, reason = risk_manager.should_close_position(100.0, 105.0, 'buy')
        assert should_close
        assert 'Take profit' in reason

    def test_stop_loss_hit_short(self, risk_manager):
        should_close, reason = risk_manager.should_close_position(100.0, 103.0, 'sell')
        assert should_close
        assert 'Stop loss' in reason

    def test_take_profit_hit_short(self, risk_manager):
        should_close, reason = risk_manager.should_close_position(100.0, 95.0, 'sell')
        assert should_close
        assert 'Take profit' in reason

    def test_no_close_in_range(self, risk_manager):
        should_close, reason = risk_manager.should_close_position(100.0, 100.5, 'buy')
        assert not should_close
        assert reason == ""


class TestDailyLimits:
    def test_can_trade_initially(self, risk_manager):
        assert risk_manager.can_trade()

    def test_daily_loss_limit(self, risk_manager):
        risk_manager.update_daily_pnl(-300)
        assert risk_manager.can_trade()
        risk_manager.update_daily_pnl(-250)
        assert not risk_manager.can_trade()

    def test_can_open_position(self, risk_manager):
        assert risk_manager.can_open_position(3)
        assert not risk_manager.can_open_position(5)


class TestTradeValidation:
    def test_valid_trade(self, risk_manager):
        valid, reason = risk_manager.validate_trade('AAPL', 150.0, 5, 2, 50000)
        assert valid
        assert reason == "Trade approved"

    def test_position_too_large(self, risk_manager):
        valid, reason = risk_manager.validate_trade('AAPL', 150.0, 10, 2, 50000)
        assert not valid
        assert 'too large' in reason

    def test_too_many_positions(self, risk_manager):
        valid, reason = risk_manager.validate_trade('AAPL', 150.0, 5, 5, 50000)
        assert not valid


class TestRiskMetrics:
    def test_get_risk_metrics(self, risk_manager):
        metrics = risk_manager.get_risk_metrics()
        assert 'daily_pnl' in metrics
        assert 'daily_trades' in metrics
        assert 'can_trade' in metrics
        assert metrics['can_trade'] is True
