"""Interactive Brokers API broker integration using ib_insync."""

import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import pandas as pd
from .base_broker import BaseBroker

logger = logging.getLogger(__name__)


class IBBroker(BaseBroker):
    """Interface to Interactive Brokers via ib_insync (TWS/Gateway)."""

    def __init__(self, host: str = '127.0.0.1', port: int = 7497, client_id: int = 1):
        """
        Initialize Interactive Brokers connection.

        Args:
            host: TWS/Gateway host address
            port: TWS/Gateway port (7497=paper TWS, 7496=live TWS,
                  4002=paper Gateway, 4001=live Gateway)
            client_id: Unique client identifier
        """
        try:
            from ib_insync import IB
        except ImportError:
            raise ImportError(
                "ib_insync is required for Interactive Brokers. "
                "Install with: pip install ib_insync"
            )

        self.ib = IB()
        self.host = host
        self.port = port
        self.client_id = client_id
        self._connect()

    def _connect(self):
        """Connect to TWS/Gateway."""
        try:
            self.ib.connect(self.host, self.port, clientId=self.client_id)
            account_values = self.ib.accountSummary()
            logger.info(f"Connected to Interactive Brokers at {self.host}:{self.port}")

            for av in account_values:
                if av.tag == 'NetLiquidation':
                    logger.info(f"Portfolio Value: ${float(av.value):,.2f}")
                elif av.tag == 'AvailableFunds':
                    logger.info(f"Available Funds: ${float(av.value):,.2f}")

        except Exception as e:
            logger.error(f"Failed to connect to Interactive Brokers: {e}")
            raise

    def _make_contract(self, symbol: str):
        """Create an IB Stock contract."""
        from ib_insync import Stock
        return Stock(symbol, 'SMART', 'USD')

    def get_account(self) -> Dict:
        """Get account information."""
        summary = self.ib.accountSummary()
        account_data = {}
        for item in summary:
            account_data[item.tag] = item.value

        return {
            'buying_power': float(account_data.get('BuyingPower', 0)),
            'cash': float(account_data.get('TotalCashValue', 0)),
            'portfolio_value': float(account_data.get('NetLiquidation', 0)),
            'equity': float(account_data.get('NetLiquidation', 0)),
            'day_trade_count': 0,
            'pattern_day_trader': False,
            'trading_blocked': False,
        }

    def get_positions(self) -> List[Dict]:
        """Get all open positions."""
        positions = self.ib.positions()
        result = []

        for pos in positions:
            contract = pos.contract
            avg_cost = pos.avgCost
            qty = pos.position

            # Get current price
            current_price = self.get_latest_price(contract.symbol)
            market_value = current_price * qty
            unrealized_pl = (current_price - avg_cost) * qty
            unrealized_plpc = (unrealized_pl / (avg_cost * abs(qty))) if avg_cost * qty != 0 else 0

            result.append({
                'symbol': contract.symbol,
                'qty': float(qty),
                'side': 'long' if qty > 0 else 'short',
                'avg_entry_price': float(avg_cost),
                'current_price': float(current_price),
                'market_value': float(market_value),
                'unrealized_pl': float(unrealized_pl),
                'unrealized_plpc': float(unrealized_plpc),
            })

        return result

    def get_position(self, symbol: str) -> Optional[Dict]:
        """Get position for a specific symbol."""
        positions = self.get_positions()
        for pos in positions:
            if pos['symbol'] == symbol:
                return pos
        return None

    def get_historical_data(
        self,
        symbol: str,
        timeframe: str = '1Min',
        start: Optional[str] = None,
        end: Optional[str] = None,
        limit: int = 1000
    ) -> pd.DataFrame:
        """Get historical bar data from IB."""
        contract = self._make_contract(symbol)
        self.ib.qualifyContracts(contract)

        # Map timeframe to IB bar size
        timeframe_map = {
            '1Min': '1 min',
            '5Min': '5 mins',
            '15Min': '15 mins',
            '1Hour': '1 hour',
            '1Day': '1 day',
        }
        bar_size = timeframe_map.get(timeframe, '5 mins')

        # Calculate duration
        if start and end:
            start_dt = datetime.strptime(start, '%Y-%m-%d')
            end_dt = datetime.strptime(end, '%Y-%m-%d')
            days = (end_dt - start_dt).days
            duration = f'{days} D'
            end_datetime = end_dt
        else:
            duration = '5 D'
            end_datetime = datetime.now()

        bars = self.ib.reqHistoricalData(
            contract,
            endDateTime=end_datetime,
            durationStr=duration,
            barSizeSetting=bar_size,
            whatToShow='TRADES',
            useRTH=True,
            formatDate=1
        )

        if not bars:
            logger.warning(f"No data returned for {symbol}")
            return pd.DataFrame()

        data = []
        for bar in bars:
            data.append({
                'open': bar.open,
                'high': bar.high,
                'low': bar.low,
                'close': bar.close,
                'volume': bar.volume,
            })

        df = pd.DataFrame(data)
        df.index = pd.DatetimeIndex([bar.date for bar in bars])
        return df

    def get_latest_price(self, symbol: str) -> float:
        """Get latest trade price for symbol."""
        try:
            contract = self._make_contract(symbol)
            self.ib.qualifyContracts(contract)
            ticker = self.ib.reqMktData(contract, '', False, False)
            self.ib.sleep(1)  # Wait for data
            price = ticker.marketPrice()
            self.ib.cancelMktData(contract)
            return float(price) if price == price else 0.0  # NaN check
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
        """Place an order through Interactive Brokers."""
        from ib_insync import MarketOrder, LimitOrder, StopOrder

        try:
            contract = self._make_contract(symbol)
            self.ib.qualifyContracts(contract)

            action = 'BUY' if side == 'buy' else 'SELL'

            if order_type == 'market':
                order = MarketOrder(action, qty)
            elif order_type == 'limit' and limit_price:
                order = LimitOrder(action, qty, limit_price)
            elif order_type == 'stop' and stop_price:
                order = StopOrder(action, qty, stop_price)
            else:
                order = MarketOrder(action, qty)

            if time_in_force == 'gtc':
                order.tif = 'GTC'
            else:
                order.tif = 'DAY'

            trade = self.ib.placeOrder(contract, order)
            self.ib.sleep(2)  # Wait for fill

            logger.info(f"Order placed: {side.upper()} {qty} {symbol} @ {order_type}")

            return {
                'id': str(trade.order.orderId),
                'symbol': symbol,
                'qty': float(qty),
                'side': side,
                'type': order_type,
                'status': trade.orderStatus.status,
                'filled_qty': float(trade.orderStatus.filled),
                'filled_avg_price': float(trade.orderStatus.avgFillPrice) if trade.orderStatus.avgFillPrice else 0.0,
            }

        except Exception as e:
            logger.error(f"Order failed: {e}")
            raise

    def cancel_order(self, order_id: str) -> bool:
        """Cancel an order."""
        try:
            for trade in self.ib.openTrades():
                if str(trade.order.orderId) == order_id:
                    self.ib.cancelOrder(trade.order)
                    logger.info(f"Order {order_id} cancelled")
                    return True
            logger.warning(f"Order {order_id} not found")
            return False
        except Exception as e:
            logger.error(f"Failed to cancel order {order_id}: {e}")
            return False

    def get_orders(self, status: str = 'all') -> List[Dict]:
        """Get orders."""
        trades = self.ib.trades() if status == 'all' else self.ib.openTrades()
        return [
            {
                'id': str(trade.order.orderId),
                'symbol': trade.contract.symbol,
                'qty': float(trade.order.totalQuantity),
                'side': 'buy' if trade.order.action == 'BUY' else 'sell',
                'type': trade.order.orderType.lower(),
                'status': trade.orderStatus.status,
                'filled_qty': float(trade.orderStatus.filled),
                'filled_avg_price': float(trade.orderStatus.avgFillPrice) if trade.orderStatus.avgFillPrice else 0.0,
                'created_at': None,
            }
            for trade in trades
        ]

    def close_position(self, symbol: str) -> bool:
        """Close position for symbol."""
        try:
            position = self.get_position(symbol)
            if not position:
                logger.warning(f"No position found for {symbol}")
                return False

            qty = abs(position['qty'])
            side = 'sell' if position['side'] == 'long' else 'buy'

            self.place_order(symbol, qty, side, 'market')
            logger.info(f"Closed position: {symbol}")
            return True
        except Exception as e:
            logger.error(f"Failed to close position {symbol}: {e}")
            return False

    def close_all_positions(self) -> bool:
        """Close all positions."""
        try:
            positions = self.get_positions()
            for pos in positions:
                self.close_position(pos['symbol'])
            logger.info("Closed all positions")
            return True
        except Exception as e:
            logger.error(f"Failed to close all positions: {e}")
            return False

    def is_market_open(self) -> bool:
        """Check if market is currently open."""
        now = datetime.now()
        # US market hours: 9:30 AM - 4:00 PM ET (simplified check)
        market_open = now.replace(hour=9, minute=30, second=0)
        market_close = now.replace(hour=16, minute=0, second=0)
        weekday = now.weekday()
        return weekday < 5 and market_open <= now <= market_close

    def get_market_hours(self) -> Dict:
        """Get market hours information."""
        now = datetime.now()
        is_open = self.is_market_open()
        next_open = now.replace(hour=9, minute=30, second=0)
        next_close = now.replace(hour=16, minute=0, second=0)

        if now > next_close:
            next_open += timedelta(days=1)
            next_close += timedelta(days=1)

        return {
            'is_open': is_open,
            'next_open': next_open,
            'next_close': next_close,
        }

    def disconnect(self):
        """Disconnect from TWS/Gateway."""
        self.ib.disconnect()
        logger.info("Disconnected from Interactive Brokers")
