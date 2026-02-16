"""Alpaca API broker integration."""

import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import alpaca_trade_api as tradeapi
import pandas as pd
from .base_broker import BaseBroker


logger = logging.getLogger(__name__)


class AlpacaBroker(BaseBroker):
    """Interface to Alpaca trading API."""

    def __init__(self, api_key: str, api_secret: str, base_url: str):
        """
        Initialize Alpaca broker connection.

        Args:
            api_key: Alpaca API key
            api_secret: Alpaca API secret
            base_url: API base URL (paper or live)
        """
        self.api = tradeapi.REST(api_key, api_secret, base_url, api_version='v2')
        self._verify_connection()

    def _verify_connection(self):
        """Verify API connection and account status."""
        try:
            account = self.api.get_account()
            logger.info(f"Connected to Alpaca - Account Status: {account.status}")
            logger.info(f"Buying Power: ${float(account.buying_power):,.2f}")
            logger.info(f"Portfolio Value: ${float(account.portfolio_value):,.2f}")

            if account.pattern_day_trader:
                logger.warning("Account is flagged as Pattern Day Trader")

            if account.trading_blocked:
                logger.error("Trading is BLOCKED on this account!")

        except Exception as e:
            logger.error(f"Failed to connect to Alpaca: {e}")
            raise

    def get_account(self) -> Dict:
        """Get account information."""
        account = self.api.get_account()
        return {
            'buying_power': float(account.buying_power),
            'cash': float(account.cash),
            'portfolio_value': float(account.portfolio_value),
            'equity': float(account.equity),
            'day_trade_count': int(account.daytrade_count),
            'pattern_day_trader': account.pattern_day_trader,
            'trading_blocked': account.trading_blocked,
        }

    def get_positions(self) -> List[Dict]:
        """Get all open positions."""
        positions = self.api.list_positions()
        return [
            {
                'symbol': pos.symbol,
                'qty': float(pos.qty),
                'side': pos.side,
                'avg_entry_price': float(pos.avg_entry_price),
                'current_price': float(pos.current_price),
                'market_value': float(pos.market_value),
                'unrealized_pl': float(pos.unrealized_pl),
                'unrealized_plpc': float(pos.unrealized_plpc),
            }
            for pos in positions
        ]

    def get_position(self, symbol: str) -> Optional[Dict]:
        """Get position for a specific symbol."""
        try:
            pos = self.api.get_position(symbol)
            return {
                'symbol': pos.symbol,
                'qty': float(pos.qty),
                'side': pos.side,
                'avg_entry_price': float(pos.avg_entry_price),
                'current_price': float(pos.current_price),
                'market_value': float(pos.market_value),
                'unrealized_pl': float(pos.unrealized_pl),
                'unrealized_plpc': float(pos.unrealized_plpc),
            }
        except Exception:
            return None

    def get_historical_data(
        self,
        symbol: str,
        timeframe: str = '1Min',
        start: Optional[str] = None,
        end: Optional[str] = None,
        limit: int = 1000
    ) -> pd.DataFrame:
        """
        Get historical bar data.

        Args:
            symbol: Stock symbol
            timeframe: Bar timeframe (1Min, 5Min, 15Min, 1Hour, 1Day)
            start: Start date (YYYY-MM-DD)
            end: End date (YYYY-MM-DD)
            limit: Maximum number of bars

        Returns:
            DataFrame with OHLCV data
        """
        if not start:
            start = (datetime.now() - timedelta(days=5)).strftime('%Y-%m-%d')
        if not end:
            end = datetime.now().strftime('%Y-%m-%d')

        barset = self.api.get_bars(
            symbol,
            timeframe,
            start=start,
            end=end,
            limit=limit
        ).df

        if barset.empty:
            logger.warning(f"No data returned for {symbol}")
            return pd.DataFrame()

        # Ensure we have the expected columns
        barset.columns = ['open', 'high', 'low', 'close', 'volume', 'trade_count', 'vwap']
        return barset[['open', 'high', 'low', 'close', 'volume']]

    def get_latest_price(self, symbol: str) -> float:
        """Get latest trade price for symbol."""
        try:
            trade = self.api.get_latest_trade(symbol)
            return float(trade.price)
        except Exception as e:
            logger.error(f"Error getting latest price for {symbol}: {e}")
            return 0.0

    def place_order(
        self,
        symbol: str,
        qty: float,
        side: str,
        order_type: str = 'market',
        time_in_force: str = 'day',
        limit_price: Optional[float] = None,
        stop_price: Optional[float] = None
    ) -> Dict:
        """
        Place an order.

        Args:
            symbol: Stock symbol
            qty: Quantity (can be fractional)
            side: 'buy' or 'sell'
            order_type: 'market', 'limit', 'stop', 'stop_limit'
            time_in_force: 'day', 'gtc', 'ioc', 'fok'
            limit_price: Limit price (for limit orders)
            stop_price: Stop price (for stop orders)

        Returns:
            Order details
        """
        try:
            order = self.api.submit_order(
                symbol=symbol,
                qty=qty,
                side=side,
                type=order_type,
                time_in_force=time_in_force,
                limit_price=limit_price,
                stop_price=stop_price
            )

            logger.info(f"Order placed: {side.upper()} {qty} {symbol} @ {order_type}")

            return {
                'id': order.id,
                'symbol': order.symbol,
                'qty': float(order.qty),
                'side': order.side,
                'type': order.type,
                'status': order.status,
                'filled_qty': float(order.filled_qty) if order.filled_qty else 0.0,
                'filled_avg_price': float(order.filled_avg_price) if order.filled_avg_price else 0.0,
            }

        except Exception as e:
            logger.error(f"Order failed: {e}")
            raise

    def cancel_order(self, order_id: str) -> bool:
        """Cancel an order."""
        try:
            self.api.cancel_order(order_id)
            logger.info(f"Order {order_id} cancelled")
            return True
        except Exception as e:
            logger.error(f"Failed to cancel order {order_id}: {e}")
            return False

    def get_orders(self, status: str = 'all') -> List[Dict]:
        """Get orders (open, closed, or all)."""
        orders = self.api.list_orders(status=status)
        return [
            {
                'id': order.id,
                'symbol': order.symbol,
                'qty': float(order.qty),
                'side': order.side,
                'type': order.type,
                'status': order.status,
                'filled_qty': float(order.filled_qty) if order.filled_qty else 0.0,
                'filled_avg_price': float(order.filled_avg_price) if order.filled_avg_price else 0.0,
                'created_at': order.created_at,
            }
            for order in orders
        ]

    def close_position(self, symbol: str) -> bool:
        """Close position for symbol."""
        try:
            self.api.close_position(symbol)
            logger.info(f"Closed position: {symbol}")
            return True
        except Exception as e:
            logger.error(f"Failed to close position {symbol}: {e}")
            return False

    def close_all_positions(self) -> bool:
        """Close all positions."""
        try:
            self.api.close_all_positions()
            logger.info("Closed all positions")
            return True
        except Exception as e:
            logger.error(f"Failed to close all positions: {e}")
            return False

    def is_market_open(self) -> bool:
        """Check if market is currently open."""
        clock = self.api.get_clock()
        return clock.is_open

    def get_market_hours(self) -> Dict:
        """Get market hours information."""
        clock = self.api.get_clock()
        return {
            'is_open': clock.is_open,
            'next_open': clock.next_open,
            'next_close': clock.next_close,
        }
