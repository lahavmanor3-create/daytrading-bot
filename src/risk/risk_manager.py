"""Risk management for trading."""

import logging
from typing import Dict, Optional
from datetime import datetime, date


logger = logging.getLogger(__name__)


class RiskManager:
    """Manages trading risk and position sizing."""

    def __init__(self, config: Dict):
        """
        Initialize risk manager.

        Args:
            config: Risk configuration dictionary
        """
        self.stop_loss_pct = config.get('stop_loss_pct', 0.02)
        self.take_profit_pct = config.get('take_profit_pct', 0.04)
        self.max_daily_loss = config.get('max_daily_loss', 500)
        self.max_positions = config.get('max_positions', 5)
        self.max_position_size = config.get('max_position_size', 1000)
        self.max_portfolio_risk = config.get('max_portfolio_risk', 0.02)

        self.daily_pnl = 0.0
        self.daily_trades = 0
        self.last_reset_date = date.today()

        logger.info(f"Risk Manager initialized - Stop Loss: {self.stop_loss_pct*100}%, "
                   f"Take Profit: {self.take_profit_pct*100}%, "
                   f"Max Daily Loss: ${self.max_daily_loss}")

    def reset_daily_stats(self):
        """Reset daily statistics."""
        today = date.today()
        if today != self.last_reset_date:
            logger.info(f"Resetting daily stats - Previous P&L: ${self.daily_pnl:.2f}, "
                       f"Trades: {self.daily_trades}")
            self.daily_pnl = 0.0
            self.daily_trades = 0
            self.last_reset_date = today

    def update_daily_pnl(self, pnl: float):
        """
        Update daily profit/loss.

        Args:
            pnl: Profit/loss amount
        """
        self.reset_daily_stats()
        self.daily_pnl += pnl
        self.daily_trades += 1
        logger.info(f"Daily P&L updated: ${self.daily_pnl:.2f} ({self.daily_trades} trades)")

    def can_trade(self) -> bool:
        """
        Check if trading is allowed based on risk rules.

        Returns:
            True if trading is allowed
        """
        self.reset_daily_stats()

        if self.daily_pnl <= -self.max_daily_loss:
            logger.warning(f"Daily loss limit reached: ${self.daily_pnl:.2f}")
            return False

        return True

    def can_open_position(self, current_positions: int) -> bool:
        """
        Check if new position can be opened.

        Args:
            current_positions: Current number of open positions

        Returns:
            True if new position is allowed
        """
        if current_positions >= self.max_positions:
            logger.warning(f"Max positions limit reached: {current_positions}/{self.max_positions}")
            return False

        return self.can_trade()

    def calculate_position_size(
        self,
        account_value: float,
        entry_price: float,
        stop_loss_price: Optional[float] = None
    ) -> float:
        """
        Calculate position size based on risk parameters.

        Args:
            account_value: Total account value
            entry_price: Entry price for the position
            stop_loss_price: Stop loss price (optional)

        Returns:
            Number of shares to purchase
        """
        # Risk-based position sizing
        if stop_loss_price:
            risk_per_share = abs(entry_price - stop_loss_price)
            max_risk = account_value * self.max_portfolio_risk

            if risk_per_share > 0:
                shares = max_risk / risk_per_share
            else:
                shares = 0
        else:
            # Fixed position size if no stop loss specified
            shares = self.max_position_size / entry_price

        # Apply maximum position size constraint
        max_shares = self.max_position_size / entry_price
        shares = min(shares, max_shares)

        # Round down to avoid over-leveraging
        shares = int(shares)

        logger.debug(f"Position size calculated: {shares} shares @ ${entry_price:.2f}")
        return shares

    def calculate_stop_loss(self, entry_price: float, side: str = 'buy') -> float:
        """
        Calculate stop loss price.

        Args:
            entry_price: Entry price
            side: 'buy' or 'sell'

        Returns:
            Stop loss price
        """
        if side == 'buy':
            stop_loss = entry_price * (1 - self.stop_loss_pct)
        else:
            stop_loss = entry_price * (1 + self.stop_loss_pct)

        return round(stop_loss, 2)

    def calculate_take_profit(self, entry_price: float, side: str = 'buy') -> float:
        """
        Calculate take profit price.

        Args:
            entry_price: Entry price
            side: 'buy' or 'sell'

        Returns:
            Take profit price
        """
        if side == 'buy':
            take_profit = entry_price * (1 + self.take_profit_pct)
        else:
            take_profit = entry_price * (1 - self.take_profit_pct)

        return round(take_profit, 2)

    def should_close_position(
        self,
        entry_price: float,
        current_price: float,
        side: str = 'buy'
    ) -> tuple[bool, str]:
        """
        Check if position should be closed based on stop loss or take profit.

        Args:
            entry_price: Entry price
            current_price: Current price
            side: 'buy' or 'sell'

        Returns:
            Tuple of (should_close, reason)
        """
        stop_loss = self.calculate_stop_loss(entry_price, side)
        take_profit = self.calculate_take_profit(entry_price, side)

        if side == 'buy':
            if current_price <= stop_loss:
                return True, f"Stop loss hit (${current_price:.2f} <= ${stop_loss:.2f})"
            elif current_price >= take_profit:
                return True, f"Take profit hit (${current_price:.2f} >= ${take_profit:.2f})"
        else:  # sell/short
            if current_price >= stop_loss:
                return True, f"Stop loss hit (${current_price:.2f} >= ${stop_loss:.2f})"
            elif current_price <= take_profit:
                return True, f"Take profit hit (${current_price:.2f} <= ${take_profit:.2f})"

        return False, ""

    def validate_trade(
        self,
        symbol: str,
        entry_price: float,
        quantity: int,
        current_positions: int,
        account_value: float
    ) -> tuple[bool, str]:
        """
        Validate a trade before execution.

        Args:
            symbol: Stock symbol
            entry_price: Entry price
            quantity: Number of shares
            current_positions: Current open positions
            account_value: Total account value

        Returns:
            Tuple of (is_valid, reason)
        """
        # Check if trading is allowed
        if not self.can_trade():
            return False, "Daily loss limit reached"

        # Check position limit
        if not self.can_open_position(current_positions):
            return False, f"Max positions limit ({self.max_positions})"

        # Check position size
        position_value = entry_price * quantity
        if position_value > self.max_position_size:
            return False, f"Position too large (${position_value:.2f} > ${self.max_position_size})"

        # Check portfolio risk
        max_risk = account_value * self.max_portfolio_risk
        position_risk = position_value * self.stop_loss_pct

        if position_risk > max_risk:
            return False, f"Position risk too high (${position_risk:.2f} > ${max_risk:.2f})"

        return True, "Trade approved"

    def get_risk_metrics(self) -> Dict:
        """
        Get current risk metrics.

        Returns:
            Dictionary of risk metrics
        """
        return {
            'daily_pnl': self.daily_pnl,
            'daily_trades': self.daily_trades,
            'max_daily_loss': self.max_daily_loss,
            'remaining_loss_buffer': self.max_daily_loss + self.daily_pnl,
            'can_trade': self.can_trade(),
            'stop_loss_pct': self.stop_loss_pct * 100,
            'take_profit_pct': self.take_profit_pct * 100,
            'max_positions': self.max_positions,
        }
