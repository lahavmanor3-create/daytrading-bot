#!/usr/bin/env python3
"""
Backtesting Script - Test strategies on historical data

Usage:
    python backtest.py
"""

import sys
import os
from datetime import datetime, timedelta
from src.utils.config_loader import load_config, validate_alpaca_keys
from src.utils.logger import setup_logger
from src.broker.alpaca_broker import AlpacaBroker
from src.strategies.momentum_rsi import MomentumRSIStrategy
from src.strategies.mean_reversion import MeanReversionStrategy
from src.strategies.breakout_strategy import BreakoutStrategy
from src.strategies.scalping_strategy import ScalpingStrategy
from src.risk.risk_manager import RiskManager
from src.backtesting.backtest_engine import BacktestEngine
import logging


def get_strategy(config):
    """Create strategy based on configuration."""
    strategy_name = config['strategy']['name']

    if strategy_name == 'momentum_rsi':
        return MomentumRSIStrategy(config['strategy'])
    elif strategy_name == 'mean_reversion':
        return MeanReversionStrategy(config['strategy'])
    elif strategy_name == 'breakout':
        return BreakoutStrategy(config['strategy'])
    elif strategy_name == 'scalping':
        return ScalpingStrategy(config['strategy'])
    else:
        raise ValueError(f"Unknown strategy: {strategy_name}")


def main():
    """Run backtest."""
    print("\n" + "=" * 70)
    print("📊 BACKTESTING ENGINE")
    print("=" * 70 + "\n")

    # Load configuration
    try:
        config = load_config()
    except FileNotFoundError as e:
        print(f"\n❌ Error: {e}\n")
        return
    except Exception as e:
        print(f"\n❌ Configuration error: {e}\n")
        return

    # Validate API keys
    if not validate_alpaca_keys(config):
        print("\n❌ Error: Alpaca API keys not configured!")
        print("Please edit config.yaml and add your Alpaca API credentials.")
        print("Get free paper trading keys at: https://alpaca.markets/\n")
        return

    # Setup logging
    setup_logger(log_level='INFO', console_output=True)
    logger = logging.getLogger(__name__)

    # Create backtest_results directory
    if not os.path.exists('backtest_results'):
        os.makedirs('backtest_results')

    try:
        # Initialize broker (for data access only)
        logger.info("Connecting to Alpaca for historical data...")
        broker = AlpacaBroker(
            config['alpaca']['api_key'],
            config['alpaca']['api_secret'],
            config['alpaca']['base_url']
        )

        # Initialize strategy
        logger.info("Initializing strategy...")
        strategy = get_strategy(config)

        # Initialize risk manager
        risk_manager = RiskManager(config['risk'])

        # Backtesting configuration
        backtest_config = config.get('backtesting', {})
        initial_capital = backtest_config.get('initial_capital', 10000)
        start_date = backtest_config.get('start_date', '2023-01-01')
        end_date = backtest_config.get('end_date', '2024-12-31')

        logger.info(f"Backtest period: {start_date} to {end_date}")
        logger.info(f"Initial capital: ${initial_capital:,.2f}")
        logger.info(f"Strategy: {config['strategy']['name']}")

        # Initialize backtest engine
        backtest = BacktestEngine(
            strategy=strategy,
            risk_manager=risk_manager,
            initial_capital=initial_capital,
            commission=backtest_config.get('commission', 0.0)
        )

        # Run backtests for each symbol
        symbols = config['trading']['symbols']
        all_results = {}

        for symbol in symbols:
            logger.info(f"\n{'='*60}")
            logger.info(f"Backtesting {symbol}...")
            logger.info(f"{'='*60}")

            try:
                # Get historical data
                logger.info(f"Fetching historical data for {symbol}...")
                data = broker.get_historical_data(
                    symbol,
                    timeframe='5Min',
                    start=start_date,
                    end=end_date,
                    limit=10000
                )

                if data.empty:
                    logger.warning(f"No data available for {symbol}")
                    continue

                logger.info(f"Got {len(data)} bars of data")

                # Run backtest
                results = backtest.run(data, symbol)
                all_results[symbol] = results

                # Print results
                print(f"\n{'='*60}")
                print(f"RESULTS FOR {symbol}")
                print(f"{'='*60}")
                print(f"Total Trades:      {results['total_trades']}")
                print(f"Winning Trades:    {results['winning_trades']}")
                print(f"Losing Trades:     {results['losing_trades']}")
                print(f"Win Rate:          {results['win_rate']:.2f}%")
                print(f"Total Return:      {results['total_return']:+.2f}%")
                print(f"Final Equity:      ${results['final_equity']:,.2f}")
                print(f"Max Drawdown:      {results['max_drawdown']:.2f}%")
                print(f"Sharpe Ratio:      {results['sharpe_ratio']:.2f}")
                print(f"Profit Factor:     {results['profit_factor']:.2f}")
                print(f"Avg Win:           ${results['avg_win']:.2f}")
                print(f"Avg Loss:          ${results['avg_loss']:.2f}")
                print(f"Largest Win:       ${results['largest_win']:.2f}")
                print(f"Largest Loss:      ${results['largest_loss']:.2f}")
                print(f"{'='*60}\n")

                # Plot results
                backtest.plot_results(results, symbol)

            except Exception as e:
                logger.error(f"Error backtesting {symbol}: {e}", exc_info=True)

        # Summary
        if all_results:
            print("\n" + "=" * 60)
            print("BACKTEST SUMMARY")
            print("=" * 60)

            total_return = sum(r['total_return'] for r in all_results.values()) / len(all_results)
            total_trades = sum(r['total_trades'] for r in all_results.values())
            avg_win_rate = sum(r['win_rate'] for r in all_results.values()) / len(all_results)

            print(f"Symbols Tested:    {len(all_results)}")
            print(f"Total Trades:      {total_trades}")
            print(f"Avg Return:        {total_return:+.2f}%")
            print(f"Avg Win Rate:      {avg_win_rate:.2f}%")
            print("=" * 60)

            logger.info(f"\n✓ Backtest complete! Results saved to backtest_results/")

    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        sys.exit(1)


if __name__ == '__main__':
    main()
