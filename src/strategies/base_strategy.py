"""Base strategy class."""

from abc import ABC, abstractmethod
import pandas as pd
from typing import Dict, Optional
import logging


logger = logging.getLogger(__name__)


class BaseStrategy(ABC):
    """Abstract base class for trading strategies."""

    def __init__(self, config: Dict):
        """
        Initialize strategy.

        Args:
            config: Strategy configuration
        """
        self.config = config
        self.name = config.get('name', 'base_strategy')
        self.indicators_config = config.get('indicators', {})

    @abstractmethod
    def generate_signal(self, data: pd.DataFrame) -> str:
        """
        Generate trading signal based on market data.

        Args:
            data: DataFrame with OHLCV data and indicators

        Returns:
            Signal: 'buy', 'sell', or 'hold'
        """
        pass

    @abstractmethod
    def add_indicators(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Add technical indicators to data.

        Args:
            data: DataFrame with OHLCV data

        Returns:
            DataFrame with indicators added
        """
        pass

    def validate_data(self, data: pd.DataFrame) -> bool:
        """
        Validate that data has required columns.

        Args:
            data: DataFrame to validate

        Returns:
            True if data is valid
        """
        required_columns = ['open', 'high', 'low', 'close', 'volume']

        for col in required_columns:
            if col not in data.columns:
                logger.error(f"Missing required column: {col}")
                return False

        if len(data) < 2:
            logger.warning("Insufficient data for analysis")
            return False

        return True

    def get_entry_price(self, data: pd.DataFrame, signal: str) -> Optional[float]:
        """
        Get entry price for signal.

        Args:
            data: DataFrame with market data
            signal: Trading signal

        Returns:
            Entry price or None
        """
        if signal == 'hold':
            return None

        # Use latest close price as entry
        return float(data['close'].iloc[-1])

    def get_signal_strength(self, data: pd.DataFrame) -> float:
        """
        Calculate signal strength (0-1).

        Args:
            data: DataFrame with market data and indicators

        Returns:
            Signal strength (0 = weak, 1 = strong)
        """
        # Default implementation - override in specific strategies
        return 0.5

    def should_enter(self, data: pd.DataFrame, symbol: str) -> tuple[bool, str, float]:
        """
        Determine if should enter position.

        Args:
            data: DataFrame with market data
            symbol: Stock symbol

        Returns:
            Tuple of (should_enter, signal, confidence)
        """
        if not self.validate_data(data):
            return False, 'hold', 0.0

        # Add indicators
        data = self.add_indicators(data)

        # Generate signal
        signal = self.generate_signal(data)

        # Calculate confidence
        confidence = self.get_signal_strength(data)

        should_enter = signal in ['buy', 'sell']

        if should_enter:
            logger.info(f"{symbol}: {signal.upper()} signal (confidence: {confidence:.2f})")

        return should_enter, signal, confidence

    def should_exit(
        self,
        data: pd.DataFrame,
        entry_signal: str,
        entry_price: float
    ) -> tuple[bool, str]:
        """
        Determine if should exit position.

        Args:
            data: DataFrame with market data
            entry_signal: Original entry signal ('buy' or 'sell')
            entry_price: Entry price

        Returns:
            Tuple of (should_exit, reason)
        """
        if not self.validate_data(data):
            return False, ""

        # Add indicators
        data = self.add_indicators(data)

        # Generate current signal
        current_signal = self.generate_signal(data)

        # Exit if signal reverses
        if entry_signal == 'buy' and current_signal == 'sell':
            return True, "Signal reversal to SELL"
        elif entry_signal == 'sell' and current_signal == 'buy':
            return True, "Signal reversal to BUY"

        return False, ""

    def get_config(self) -> Dict:
        """Get strategy configuration."""
        return {
            'name': self.name,
            'indicators': self.indicators_config
        }
