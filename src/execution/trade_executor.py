"""Live trade execution engine."""

import time
import logging
from datetime import datetime
from typing import Dict, Optional
from ..broker.alpaca_broker import AlpacaBroker
from ..strategies.base_strategy import BaseStrategy
from ..risk.risk_manager import RiskManager


logger = logging.getLogger(__name__)


class TradeExecutor:
    """Execute trades based on strategy signals."""

    def __init__(
        self,
        broker: AlpacaBroker,
        strategy: BaseStrategy,
        risk_manager: RiskManager,
        symbols: list
    ):
        """
        Initialize trade executor.

        Args:
            broker: Broker instance
            strategy: Trading strategy
            risk_manager: Risk manager
            symbols: List of symbols to trade
        """
        self.broker = broker
        self.strategy = strategy
        self.risk_manager = risk_manager
        self.symbols = symbols

        self.active_positions = {}  # symbol -> position info

        logger.info(f"TradeExecutor initialized for symbols: {', '.join(symbols)}")

    def scan_for_signals(self) -> Dict[str, tuple]:
        """
        Scan all symbols for trading signals.

        Returns:
            Dictionary of {symbol: (should_enter, signal, confidence)}
        """
        signals = {}

        for symbol in self.symbols:
            try:
                # Get historical data
                data = self.broker.get_historical_data(symbol, timeframe='5Min', limit=100)

                if data.empty:
                    logger.warning(f"No data for {symbol}")
                    continue

                # Check for entry signal
                should_enter, signal, confidence = self.strategy.should_enter(data, symbol)

                if should_enter:
                    signals[symbol] = (should_enter, signal, confidence)
                    logger.info(f"{symbol}: {signal.upper()} signal (confidence: {confidence:.2f})")

            except Exception as e:
                logger.error(f"Error scanning {symbol}: {e}")

        return signals

    def execute_entry(self, symbol: str, signal: str) -> bool:
        """
        Execute entry trade.

        Args:
            symbol: Stock symbol
            signal: 'buy' or 'sell'

        Returns:
            True if trade executed successfully
        """
        try:
            # Check if we can trade
            account = self.broker.get_account()
            current_positions = len(self.broker.get_positions())

            if not self.risk_manager.can_open_position(current_positions):
                logger.warning(f"Cannot open position for {symbol} - risk limits")
                return False

            # Get current price
            current_price = self.broker.get_latest_price(symbol)

            if current_price == 0:
                logger.error(f"Invalid price for {symbol}")
                return False

            # Calculate position size
            stop_loss_price = self.risk_manager.calculate_stop_loss(current_price, signal)
            quantity = self.risk_manager.calculate_position_size(
                account['equity'],
                current_price,
                stop_loss_price
            )

            if quantity == 0:
                logger.warning(f"Position size too small for {symbol}")
                return False

            # Validate trade
            is_valid, reason = self.risk_manager.validate_trade(
                symbol,
                current_price,
                quantity,
                current_positions,
                account['equity']
            )

            if not is_valid:
                logger.warning(f"Trade validation failed for {symbol}: {reason}")
                return False

            # Place order
            order = self.broker.place_order(
                symbol=symbol,
                qty=quantity,
                side=signal,
                order_type='market',
                time_in_force='day'
            )

            # Wait for fill
            time.sleep(2)

            # Get filled price
            filled_price = order.get('filled_avg_price', current_price)

            # Calculate stops
            stop_loss = self.risk_manager.calculate_stop_loss(filled_price, signal)
            take_profit = self.risk_manager.calculate_take_profit(filled_price, signal)

            # Track position
            self.active_positions[symbol] = {
                'entry_price': filled_price,
                'quantity': quantity,
                'signal': signal,
                'entry_time': datetime.now(),
                'stop_loss': stop_loss,
                'take_profit': take_profit,
                'order_id': order['id']
            }

            logger.info(f"✓ OPENED {signal.upper()} {quantity} {symbol} @ ${filled_price:.2f} | "
                       f"SL: ${stop_loss:.2f}, TP: ${take_profit:.2f}")

            return True

        except Exception as e:
            logger.error(f"Error executing entry for {symbol}: {e}")
            return False

    def check_exits(self):
        """Check all active positions for exit signals."""
        for symbol in list(self.active_positions.keys()):
            try:
                position_info = self.active_positions[symbol]

                # Get current data
                data = self.broker.get_historical_data(symbol, timeframe='5Min', limit=100)
                current_price = self.broker.get_latest_price(symbol)

                if data.empty or current_price == 0:
                    logger.warning(f"No data for exit check: {symbol}")
                    continue

                # Check risk management exit
                should_close_risk, risk_reason = self.risk_manager.should_close_position(
                    position_info['entry_price'],
                    current_price,
                    position_info['signal']
                )

                # Check strategy exit
                should_close_strategy, strategy_reason = self.strategy.should_exit(
                    data,
                    position_info['signal'],
                    position_info['entry_price']
                )

                should_close = should_close_risk or should_close_strategy
                reason = risk_reason if should_close_risk else strategy_reason

                if should_close:
                    self.execute_exit(symbol, reason)

            except Exception as e:
                logger.error(f"Error checking exit for {symbol}: {e}")

    def execute_exit(self, symbol: str, reason: str = "") -> bool:
        """
        Execute exit trade.

        Args:
            symbol: Stock symbol
            reason: Exit reason

        Returns:
            True if exit executed successfully
        """
        try:
            if symbol not in self.active_positions:
                logger.warning(f"No active position for {symbol}")
                return False

            position_info = self.active_positions[symbol]

            # Close position
            success = self.broker.close_position(symbol)

            if success:
                # Calculate P&L
                current_price = self.broker.get_latest_price(symbol)
                entry_price = position_info['entry_price']
                quantity = position_info['quantity']

                if position_info['signal'] == 'buy':
                    pnl = (current_price - entry_price) * quantity
                else:
                    pnl = (entry_price - current_price) * quantity

                pnl_pct = (pnl / (entry_price * quantity)) * 100

                # Update risk manager
                self.risk_manager.update_daily_pnl(pnl)

                logger.info(f"✓ CLOSED {symbol} @ ${current_price:.2f} | "
                           f"P&L: ${pnl:.2f} ({pnl_pct:+.2f}%) | {reason}")

                # Remove from active positions
                del self.active_positions[symbol]

                return True

        except Exception as e:
            logger.error(f"Error executing exit for {symbol}: {e}")
            return False

        return False

    def run_iteration(self):
        """Run one iteration of the trading loop."""
        try:
            # Check market status
            if not self.broker.is_market_open():
                logger.debug("Market is closed")
                return

            # Check risk limits
            if not self.risk_manager.can_trade():
                logger.warning("Risk limits reached - no new trades")
                # Still check exits for active positions
                self.check_exits()
                return

            # Check exits for active positions
            self.check_exits()

            # Scan for new entry signals
            signals = self.scan_for_signals()

            # Execute entries
            for symbol, (should_enter, signal, confidence) in signals.items():
                if symbol not in self.active_positions:
                    self.execute_entry(symbol, signal)

        except Exception as e:
            logger.error(f"Error in trading iteration: {e}")

    def close_all_positions(self, reason: str = "Manual close"):
        """Close all active positions."""
        logger.info(f"Closing all positions: {reason}")

        for symbol in list(self.active_positions.keys()):
            self.execute_exit(symbol, reason)

    def get_status(self) -> Dict:
        """Get current status."""
        account = self.broker.get_account()
        risk_metrics = self.risk_manager.get_risk_metrics()

        return {
            'account': account,
            'active_positions': len(self.active_positions),
            'positions': self.active_positions,
            'risk_metrics': risk_metrics,
            'symbols': self.symbols
        }
