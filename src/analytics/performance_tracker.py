"""Performance analytics, trade journal, and reporting."""

import json
import logging
import os
from datetime import datetime, date, timedelta
from typing import Dict, List, Optional
import pandas as pd
import numpy as np

logger = logging.getLogger(__name__)


class PerformanceTracker:
    """Track, log, and analyze trading performance."""

    def __init__(self, log_dir: str = 'trade_logs'):
        """
        Initialize performance tracker.

        Args:
            log_dir: Directory to store trade logs and reports
        """
        self.log_dir = log_dir
        self.trades: List[Dict] = []
        self.daily_snapshots: List[Dict] = []
        self.session_start = datetime.now()
        self.initial_equity = 0.0

        os.makedirs(log_dir, exist_ok=True)
        logger.info(f"PerformanceTracker initialized, logging to {log_dir}/")

    def set_initial_equity(self, equity: float):
        """Set the starting equity for return calculations."""
        self.initial_equity = equity

    def record_trade(
        self,
        symbol: str,
        side: str,
        quantity: float,
        entry_price: float,
        exit_price: float,
        pnl: float,
        entry_time: datetime,
        exit_time: datetime,
        strategy: str = '',
        exit_reason: str = ''
    ):
        """Record a completed trade to the journal."""
        trade = {
            'symbol': symbol,
            'side': side,
            'quantity': quantity,
            'entry_price': entry_price,
            'exit_price': exit_price,
            'pnl': pnl,
            'pnl_pct': (pnl / (entry_price * quantity)) * 100 if entry_price * quantity != 0 else 0,
            'entry_time': entry_time.isoformat(),
            'exit_time': exit_time.isoformat(),
            'duration_minutes': (exit_time - entry_time).total_seconds() / 60,
            'strategy': strategy,
            'exit_reason': exit_reason,
            'date': exit_time.strftime('%Y-%m-%d'),
        }
        self.trades.append(trade)

        # Log to file
        self._append_to_journal(trade)

        logger.info(
            f"Trade logged: {side.upper()} {quantity} {symbol} | "
            f"P&L: ${pnl:+.2f} ({trade['pnl_pct']:+.2f}%) | {exit_reason}"
        )

    def record_daily_snapshot(self, equity: float, positions: int, daily_pnl: float):
        """Record end-of-day portfolio snapshot."""
        snapshot = {
            'date': date.today().isoformat(),
            'equity': equity,
            'positions': positions,
            'daily_pnl': daily_pnl,
            'cumulative_return': ((equity - self.initial_equity) / self.initial_equity * 100)
            if self.initial_equity > 0 else 0,
        }
        self.daily_snapshots.append(snapshot)

    def get_session_stats(self) -> Dict:
        """Get stats for the current trading session."""
        if not self.trades:
            return {
                'session_duration': str(datetime.now() - self.session_start),
                'total_trades': 0,
                'net_pnl': 0.0,
            }

        df = pd.DataFrame(self.trades)
        winners = df[df['pnl'] > 0]
        losers = df[df['pnl'] < 0]

        return {
            'session_duration': str(datetime.now() - self.session_start).split('.')[0],
            'total_trades': len(df),
            'winning_trades': len(winners),
            'losing_trades': len(losers),
            'win_rate': len(winners) / len(df) * 100 if len(df) > 0 else 0,
            'net_pnl': df['pnl'].sum(),
            'gross_profit': winners['pnl'].sum() if len(winners) > 0 else 0,
            'gross_loss': losers['pnl'].sum() if len(losers) > 0 else 0,
            'avg_win': winners['pnl'].mean() if len(winners) > 0 else 0,
            'avg_loss': losers['pnl'].mean() if len(losers) > 0 else 0,
            'largest_win': winners['pnl'].max() if len(winners) > 0 else 0,
            'largest_loss': losers['pnl'].min() if len(losers) > 0 else 0,
            'avg_duration_min': df['duration_minutes'].mean(),
            'profit_factor': abs(winners['pnl'].sum() / losers['pnl'].sum())
            if len(losers) > 0 and losers['pnl'].sum() != 0 else float('inf'),
        }

    def get_daily_report(self, target_date: Optional[str] = None) -> Dict:
        """Generate a daily performance report."""
        if not self.trades:
            return {'date': target_date or date.today().isoformat(), 'total_trades': 0}

        df = pd.DataFrame(self.trades)
        target = target_date or date.today().isoformat()
        daily = df[df['date'] == target]

        if daily.empty:
            return {'date': target, 'total_trades': 0}

        winners = daily[daily['pnl'] > 0]
        losers = daily[daily['pnl'] < 0]

        # Per-symbol breakdown
        symbol_stats = {}
        for symbol in daily['symbol'].unique():
            sym_trades = daily[daily['symbol'] == symbol]
            symbol_stats[symbol] = {
                'trades': len(sym_trades),
                'pnl': sym_trades['pnl'].sum(),
                'win_rate': len(sym_trades[sym_trades['pnl'] > 0]) / len(sym_trades) * 100,
            }

        # Hourly PnL distribution
        daily_copy = daily.copy()
        daily_copy['exit_hour'] = pd.to_datetime(daily_copy['exit_time']).dt.hour
        hourly_pnl = daily_copy.groupby('exit_hour')['pnl'].sum().to_dict()

        return {
            'date': target,
            'total_trades': len(daily),
            'winning_trades': len(winners),
            'losing_trades': len(losers),
            'win_rate': len(winners) / len(daily) * 100 if len(daily) > 0 else 0,
            'net_pnl': daily['pnl'].sum(),
            'avg_trade_pnl': daily['pnl'].mean(),
            'best_trade': daily.loc[daily['pnl'].idxmax()].to_dict() if len(daily) > 0 else None,
            'worst_trade': daily.loc[daily['pnl'].idxmin()].to_dict() if len(daily) > 0 else None,
            'symbol_breakdown': symbol_stats,
            'hourly_pnl': hourly_pnl,
            'avg_holding_time_min': daily['duration_minutes'].mean(),
        }

    def get_strategy_comparison(self) -> Dict:
        """Compare performance across different strategies."""
        if not self.trades:
            return {}

        df = pd.DataFrame(self.trades)
        strategies = {}

        for strategy in df['strategy'].unique():
            strat_trades = df[df['strategy'] == strategy]
            winners = strat_trades[strat_trades['pnl'] > 0]
            losers = strat_trades[strat_trades['pnl'] < 0]

            strategies[strategy] = {
                'total_trades': len(strat_trades),
                'win_rate': len(winners) / len(strat_trades) * 100 if len(strat_trades) > 0 else 0,
                'net_pnl': strat_trades['pnl'].sum(),
                'avg_pnl': strat_trades['pnl'].mean(),
                'profit_factor': abs(winners['pnl'].sum() / losers['pnl'].sum())
                if len(losers) > 0 and losers['pnl'].sum() != 0 else float('inf'),
                'avg_duration_min': strat_trades['duration_minutes'].mean(),
            }

        return strategies

    def calculate_drawdown_series(self) -> pd.DataFrame:
        """Calculate running drawdown from daily snapshots."""
        if not self.daily_snapshots:
            return pd.DataFrame()

        df = pd.DataFrame(self.daily_snapshots)
        df['peak_equity'] = df['equity'].expanding().max()
        df['drawdown'] = (df['equity'] - df['peak_equity']) / df['peak_equity'] * 100
        return df[['date', 'equity', 'peak_equity', 'drawdown']]

    def get_risk_adjusted_metrics(self) -> Dict:
        """Calculate risk-adjusted performance metrics."""
        if len(self.trades) < 2:
            return {}

        df = pd.DataFrame(self.trades)
        returns = df['pnl_pct'].values

        mean_return = np.mean(returns)
        std_return = np.std(returns) if np.std(returns) != 0 else 1

        # Sharpe-like ratio (per-trade, not annualized)
        sharpe = mean_return / std_return

        # Sortino ratio (only penalizes downside volatility)
        downside_returns = returns[returns < 0]
        downside_std = np.std(downside_returns) if len(downside_returns) > 0 and np.std(downside_returns) != 0 else 1
        sortino = mean_return / downside_std

        # Max consecutive wins/losses
        streaks = self._calculate_streaks(df['pnl'].values)

        # Expectancy
        win_rate = len(df[df['pnl'] > 0]) / len(df)
        avg_win = df[df['pnl'] > 0]['pnl'].mean() if len(df[df['pnl'] > 0]) > 0 else 0
        avg_loss = abs(df[df['pnl'] < 0]['pnl'].mean()) if len(df[df['pnl'] < 0]) > 0 else 1
        expectancy = (win_rate * avg_win) - ((1 - win_rate) * avg_loss)

        return {
            'sharpe_per_trade': sharpe,
            'sortino_per_trade': sortino,
            'expectancy': expectancy,
            'max_consecutive_wins': streaks['max_wins'],
            'max_consecutive_losses': streaks['max_losses'],
            'current_streak': streaks['current'],
            'recovery_factor': abs(df['pnl'].sum() / df[df['pnl'] < 0]['pnl'].sum())
            if len(df[df['pnl'] < 0]) > 0 and df[df['pnl'] < 0]['pnl'].sum() != 0 else float('inf'),
        }

    def _calculate_streaks(self, pnl_values: np.ndarray) -> Dict:
        """Calculate win/loss streaks."""
        max_wins = 0
        max_losses = 0
        current_wins = 0
        current_losses = 0

        for pnl in pnl_values:
            if pnl > 0:
                current_wins += 1
                current_losses = 0
                max_wins = max(max_wins, current_wins)
            elif pnl < 0:
                current_losses += 1
                current_wins = 0
                max_losses = max(max_losses, current_losses)
            else:
                current_wins = 0
                current_losses = 0

        current = current_wins if current_wins > 0 else -current_losses

        return {
            'max_wins': max_wins,
            'max_losses': max_losses,
            'current': current,
        }

    def _append_to_journal(self, trade: Dict):
        """Append trade to the daily journal file."""
        journal_file = os.path.join(self.log_dir, f"trades_{trade['date']}.jsonl")
        with open(journal_file, 'a') as f:
            f.write(json.dumps(trade) + '\n')

    def save_report(self, filename: Optional[str] = None):
        """Save a comprehensive performance report."""
        if not filename:
            filename = os.path.join(
                self.log_dir,
                f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            )

        report = {
            'generated_at': datetime.now().isoformat(),
            'session_stats': self.get_session_stats(),
            'daily_report': self.get_daily_report(),
            'strategy_comparison': self.get_strategy_comparison(),
            'risk_adjusted_metrics': self.get_risk_adjusted_metrics(),
            'total_trades_logged': len(self.trades),
        }

        with open(filename, 'w') as f:
            json.dump(report, f, indent=2, default=str)

        logger.info(f"Performance report saved to {filename}")
        return filename

    def load_historical_trades(self, date_str: Optional[str] = None) -> List[Dict]:
        """Load trades from journal files."""
        trades = []

        if date_str:
            journal_file = os.path.join(self.log_dir, f"trades_{date_str}.jsonl")
            if os.path.exists(journal_file):
                with open(journal_file, 'r') as f:
                    for line in f:
                        if line.strip():
                            trades.append(json.loads(line))
        else:
            # Load all journal files
            for filename in sorted(os.listdir(self.log_dir)):
                if filename.startswith('trades_') and filename.endswith('.jsonl'):
                    filepath = os.path.join(self.log_dir, filename)
                    with open(filepath, 'r') as f:
                        for line in f:
                            if line.strip():
                                trades.append(json.loads(line))

        return trades

    def print_summary(self):
        """Print a formatted performance summary to the console."""
        stats = self.get_session_stats()

        print("\n" + "=" * 60)
        print("PERFORMANCE SUMMARY")
        print("=" * 60)
        print(f"Session Duration:    {stats.get('session_duration', 'N/A')}")
        print(f"Total Trades:        {stats.get('total_trades', 0)}")
        print(f"Win Rate:            {stats.get('win_rate', 0):.1f}%")
        print(f"Net P&L:             ${stats.get('net_pnl', 0):+.2f}")
        print(f"Gross Profit:        ${stats.get('gross_profit', 0):+.2f}")
        print(f"Gross Loss:          ${stats.get('gross_loss', 0):+.2f}")
        print(f"Profit Factor:       {stats.get('profit_factor', 0):.2f}")
        print(f"Avg Win:             ${stats.get('avg_win', 0):+.2f}")
        print(f"Avg Loss:            ${stats.get('avg_loss', 0):+.2f}")
        print(f"Largest Win:         ${stats.get('largest_win', 0):+.2f}")
        print(f"Largest Loss:        ${stats.get('largest_loss', 0):+.2f}")
        print(f"Avg Duration:        {stats.get('avg_duration_min', 0):.1f} min")
        print("=" * 60 + "\n")
