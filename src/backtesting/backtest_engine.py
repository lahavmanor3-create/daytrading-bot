"""Backtesting engine for strategy evaluation."""

import pandas as pd
import numpy as np
from datetime import datetime
from typing import Dict, List
import logging
from ..strategies.base_strategy import BaseStrategy
from ..risk.risk_manager import RiskManager


logger = logging.getLogger(__name__)


class BacktestEngine:
    """Backtest trading strategies on historical data."""

    def __init__(
        self,
        strategy: BaseStrategy,
        risk_manager: RiskManager,
        initial_capital: float = 10000,
        commission: float = 0.0
    ):
        """
        Initialize backtest engine.

        Args:
            strategy: Trading strategy to test
            risk_manager: Risk manager
            initial_capital: Starting capital
            commission: Commission per trade (dollars or percentage)
        """
        self.strategy = strategy
        self.risk_manager = risk_manager
        self.initial_capital = initial_capital
        self.commission = commission

        self.reset()

    def reset(self):
        """Reset backtest state."""
        self.capital = self.initial_capital
        self.positions = {}
        self.trades = []
        self.equity_curve = []
        self.daily_returns = []

    def run(self, data: pd.DataFrame, symbol: str) -> Dict:
        """
        Run backtest on historical data.

        Args:
            data: DataFrame with OHLCV data
            symbol: Stock symbol

        Returns:
            Dictionary with backtest results
        """
        self.reset()

        if data.empty or len(data) < 51:
            logger.warning(f"Insufficient data for backtesting {symbol} ({len(data)} bars)")
            return self._calculate_metrics()

        logger.info(f"Running backtest for {symbol} from {data.index[0]} to {data.index[-1]}")
        logger.info(f"Initial capital: ${self.initial_capital:,.2f}")

        for i in range(50, len(data)):  # Start after enough data for indicators
            current_data = data.iloc[:i+1]
            current_bar = data.iloc[i]
            current_price = float(current_bar['close'])

            # Check existing positions
            if symbol in self.positions:
                self._check_exit(symbol, current_data, current_price, i)
            else:
                self._check_entry(symbol, current_data, current_price, i)

            # Record equity
            equity = self._calculate_equity(current_price)
            self.equity_curve.append({
                'date': current_bar.name,
                'equity': equity,
                'cash': self.capital
            })

        results = self._calculate_metrics()

        logger.info(f"Backtest complete - Final equity: ${results['final_equity']:,.2f}, "
                   f"Total return: {results['total_return']:.2f}%, "
                   f"Win rate: {results['win_rate']:.2f}%")

        return results

    def _check_entry(self, symbol: str, data: pd.DataFrame, price: float, index: int):
        """Check for entry signals (supports both long and short positions)."""
        should_enter, signal, confidence = self.strategy.should_enter(data, symbol)

        if should_enter and signal in ('buy', 'sell'):
            # Calculate position size
            quantity = self.risk_manager.calculate_position_size(
                self.capital,
                price,
                self.risk_manager.calculate_stop_loss(price, signal)
            )

            if quantity == 0:
                return

            position_value = price * quantity

            # Check if we have enough capital (margin for shorts)
            if position_value > self.capital:
                quantity = int(self.capital / price)
                position_value = price * quantity

            if quantity > 0:
                cost = position_value + (position_value * self.commission)

                if cost <= self.capital:
                    if signal == 'buy':
                        self.capital -= cost
                    else:
                        # Short: receive proceeds but hold margin
                        self.capital -= (position_value * self.commission)

                    self.positions[symbol] = {
                        'entry_price': price,
                        'quantity': quantity,
                        'entry_date': data.index[index],
                        'signal': signal,
                        'stop_loss': self.risk_manager.calculate_stop_loss(price, signal),
                        'take_profit': self.risk_manager.calculate_take_profit(price, signal)
                    }

                    logger.debug(f"[{data.index[index]}] OPEN {signal.upper()}: {quantity} @ ${price:.2f}")

    def _check_exit(self, symbol: str, data: pd.DataFrame, price: float, index: int):
        """Check for exit signals."""
        position = self.positions[symbol]
        entry_price = position['entry_price']
        quantity = position['quantity']

        # Check risk management exit
        should_close_risk, risk_reason = self.risk_manager.should_close_position(
            entry_price,
            price,
            position['signal']
        )

        # Check strategy exit
        should_close_strategy, strategy_reason = self.strategy.should_exit(
            data,
            position['signal'],
            entry_price
        )

        should_close = should_close_risk or should_close_strategy
        reason = risk_reason if should_close_risk else strategy_reason

        if should_close:
            commission_cost = price * quantity * self.commission

            if position['signal'] == 'buy':
                # Long exit: sell shares
                proceeds = (price * quantity) - commission_cost
                self.capital += proceeds
                pnl = (price - entry_price) * quantity - commission_cost
            else:
                # Short exit: buy to cover
                pnl = (entry_price - price) * quantity - commission_cost
                self.capital += (entry_price * quantity) + pnl

            pnl_pct = (pnl / (entry_price * quantity)) * 100

            # Record trade
            self.trades.append({
                'symbol': symbol,
                'entry_date': position['entry_date'],
                'exit_date': data.index[index],
                'entry_price': entry_price,
                'exit_price': price,
                'quantity': quantity,
                'pnl': pnl,
                'pnl_pct': pnl_pct,
                'reason': reason,
                'duration': (data.index[index] - position['entry_date']).days
            })

            logger.debug(f"[{data.index[index]}] CLOSE: {quantity} @ ${price:.2f} | "
                        f"P&L: ${pnl:.2f} ({pnl_pct:.2f}%) | {reason}")

            del self.positions[symbol]

    def _calculate_equity(self, current_price: float) -> float:
        """Calculate current equity (cash + position values)."""
        equity = self.capital

        for symbol, position in self.positions.items():
            if position['signal'] == 'buy':
                equity += current_price * position['quantity']
            else:
                # Short position: profit when price drops
                equity += (position['entry_price'] * position['quantity']) + \
                          (position['entry_price'] - current_price) * position['quantity']

        return equity

    def _calculate_metrics(self) -> Dict:
        """Calculate performance metrics."""
        if len(self.trades) == 0:
            return {
                'total_trades': 0,
                'winning_trades': 0,
                'losing_trades': 0,
                'win_rate': 0.0,
                'total_return': 0.0,
                'final_equity': self.capital,
                'max_drawdown': 0.0,
                'sharpe_ratio': 0.0,
                'profit_factor': 0.0,
                'avg_win': 0.0,
                'avg_loss': 0.0,
                'largest_win': 0.0,
                'largest_loss': 0.0
            }

        trades_df = pd.DataFrame(self.trades)

        winning_trades = trades_df[trades_df['pnl'] > 0]
        losing_trades = trades_df[trades_df['pnl'] < 0]

        total_trades = len(trades_df)
        num_winning = len(winning_trades)
        num_losing = len(losing_trades)

        win_rate = (num_winning / total_trades * 100) if total_trades > 0 else 0

        # Returns
        final_equity = self.capital
        for symbol, position in self.positions.items():
            final_equity += position['entry_price'] * position['quantity']

        total_return = ((final_equity - self.initial_capital) / self.initial_capital) * 100

        # Max drawdown
        equity_df = pd.DataFrame(self.equity_curve)
        if len(equity_df) > 0:
            equity_series = equity_df['equity']
            running_max = equity_series.expanding().max()
            drawdown = (equity_series - running_max) / running_max
            max_drawdown = abs(drawdown.min()) * 100
        else:
            max_drawdown = 0.0

        # Sharpe ratio (simplified - assumes daily returns)
        if len(equity_df) > 1:
            returns = equity_df['equity'].pct_change().dropna()
            if len(returns) > 0 and returns.std() != 0:
                sharpe_ratio = (returns.mean() / returns.std()) * np.sqrt(252)  # Annualized
            else:
                sharpe_ratio = 0.0
        else:
            sharpe_ratio = 0.0

        # Profit factor
        gross_profit = winning_trades['pnl'].sum() if num_winning > 0 else 0
        gross_loss = abs(losing_trades['pnl'].sum()) if num_losing > 0 else 0
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else 0

        # Average win/loss
        avg_win = winning_trades['pnl'].mean() if num_winning > 0 else 0
        avg_loss = losing_trades['pnl'].mean() if num_losing > 0 else 0

        # Largest win/loss
        largest_win = winning_trades['pnl'].max() if num_winning > 0 else 0
        largest_loss = losing_trades['pnl'].min() if num_losing > 0 else 0

        return {
            'total_trades': total_trades,
            'winning_trades': num_winning,
            'losing_trades': num_losing,
            'win_rate': win_rate,
            'total_return': total_return,
            'final_equity': final_equity,
            'max_drawdown': max_drawdown,
            'sharpe_ratio': sharpe_ratio,
            'profit_factor': profit_factor,
            'avg_win': avg_win,
            'avg_loss': avg_loss,
            'largest_win': largest_win,
            'largest_loss': largest_loss,
            'trades': trades_df.to_dict('records') if len(trades_df) > 0 else []
        }

    def plot_results(self, results: Dict, symbol: str):
        """
        Plot backtest results.

        Args:
            results: Backtest results dictionary
            symbol: Stock symbol
        """
        try:
            import matplotlib.pyplot as plt

            equity_df = pd.DataFrame(self.equity_curve)
            if len(equity_df) == 0:
                logger.warning("No equity data to plot")
                return

            equity_df.set_index('date', inplace=True)

            fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 8))

            # Equity curve
            ax1.plot(equity_df.index, equity_df['equity'], label='Equity', linewidth=2)
            ax1.axhline(y=self.initial_capital, color='r', linestyle='--', label='Initial Capital')
            ax1.set_title(f'{symbol} - Equity Curve')
            ax1.set_ylabel('Equity ($)')
            ax1.legend()
            ax1.grid(True, alpha=0.3)

            # Drawdown
            running_max = equity_df['equity'].expanding().max()
            drawdown = (equity_df['equity'] - running_max) / running_max * 100

            ax2.fill_between(drawdown.index, drawdown, 0, color='red', alpha=0.3)
            ax2.set_title('Drawdown')
            ax2.set_ylabel('Drawdown (%)')
            ax2.set_xlabel('Date')
            ax2.grid(True, alpha=0.3)

            plt.tight_layout()
            plt.savefig(f'backtest_results/{symbol}_backtest.png')
            logger.info(f"Results plot saved to backtest_results/{symbol}_backtest.png")

        except ImportError:
            logger.warning("Matplotlib not available for plotting")
        except Exception as e:
            logger.error(f"Error plotting results: {e}")
