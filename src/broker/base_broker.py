"""Abstract base class for broker integrations."""

from abc import ABC, abstractmethod
from typing import Dict, List, Optional
import pandas as pd


class BaseBroker(ABC):
    """Abstract broker interface for multi-broker support."""

    @abstractmethod
    def get_account(self) -> Dict:
        """
        Get account information.

        Returns:
            Dictionary with keys: buying_power, cash, portfolio_value,
            equity, trading_blocked
        """
        pass

    @abstractmethod
    def get_positions(self) -> List[Dict]:
        """
        Get all open positions.

        Returns:
            List of position dicts with keys: symbol, qty, side,
            avg_entry_price, current_price, market_value,
            unrealized_pl, unrealized_plpc
        """
        pass

    @abstractmethod
    def get_position(self, symbol: str) -> Optional[Dict]:
        """Get position for a specific symbol."""
        pass

    @abstractmethod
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

        Returns:
            DataFrame with columns: open, high, low, close, volume
        """
        pass

    @abstractmethod
    def get_latest_price(self, symbol: str) -> float:
        """Get latest trade price for symbol."""
        pass

    @abstractmethod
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

        Returns:
            Order details dict with keys: id, symbol, qty, side,
            type, status, filled_qty, filled_avg_price
        """
        pass

    @abstractmethod
    def cancel_order(self, order_id: str) -> bool:
        """Cancel an order."""
        pass

    @abstractmethod
    def get_orders(self, status: str = 'all') -> List[Dict]:
        """Get orders by status."""
        pass

    @abstractmethod
    def close_position(self, symbol: str) -> bool:
        """Close position for symbol."""
        pass

    @abstractmethod
    def close_all_positions(self) -> bool:
        """Close all positions."""
        pass

    @abstractmethod
    def is_market_open(self) -> bool:
        """Check if market is currently open."""
        pass

    @abstractmethod
    def get_market_hours(self) -> Dict:
        """Get market hours information."""
        pass
