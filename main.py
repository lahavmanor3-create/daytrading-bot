#!/usr/bin/env python3
"""
Daytrading Bot - Main Entry Point

⚠️  WARNING: FOR EDUCATIONAL PURPOSES ONLY ⚠️
⚠️  USE AT YOUR OWN RISK - NO GUARANTEES OF PROFIT ⚠️
⚠️  START WITH PAPER TRADING ONLY ⚠️
"""

import time
import signal
import sys
from src.utils.config_loader import load_config, validate_alpaca_keys
from src.utils.logger import setup_logger
from src.broker.alpaca_broker import AlpacaBroker
from src.broker.ib_broker import IBBroker
from src.strategies.momentum_rsi import MomentumRSIStrategy
from src.strategies.mean_reversion import MeanReversionStrategy
from src.strategies.breakout_strategy import BreakoutStrategy
from src.strategies.scalping_strategy import ScalpingStrategy
from src.risk.risk_manager import RiskManager
from src.execution.trade_executor import TradeExecutor
from src.analytics.performance_tracker import PerformanceTracker
import logging


logger = None
executor = None
tracker = None


def signal_handler(sig, frame):
    """Handle shutdown gracefully."""
    logger.warning("\n\nShutdown signal received. Closing positions...")

    if executor:
        try:
            executor.close_all_positions(reason="Shutdown")
            logger.info("All positions closed.")
        except Exception as e:
            logger.error(f"Error closing positions: {e}")

    if tracker:
        tracker.print_summary()
        tracker.save_report()

    logger.info("Exiting...")
    sys.exit(0)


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


def get_broker(config):
    """Create broker based on configuration."""
    broker_name = config.get('broker', {}).get('name', 'alpaca')

    if broker_name == 'alpaca':
        return AlpacaBroker(
            config['alpaca']['api_key'],
            config['alpaca']['api_secret'],
            config['alpaca']['base_url']
        )
    elif broker_name == 'interactive_brokers':
        ib_config = config.get('interactive_brokers', {})
        return IBBroker(
            host=ib_config.get('host', '127.0.0.1'),
            port=ib_config.get('port', 7497),
            client_id=ib_config.get('client_id', 1)
        )
    else:
        raise ValueError(f"Unknown broker: {broker_name}")


def main():
    """Main trading loop."""
    global logger, executor, tracker

    # Display warnings
    print("\n" + "=" * 70)
    print("⚠️  DAYTRADING BOT - EDUCATIONAL PURPOSES ONLY ⚠️")
    print("=" * 70)
    print("⚠️  WARNING: Daytrading is extremely risky")
    print("⚠️  WARNING: Most daytraders lose money")
    print("⚠️  WARNING: Never risk money you can't afford to lose")
    print("⚠️  WARNING: Start with paper trading ONLY")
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

    # Validate API keys (only required for Alpaca)
    broker_name = config.get('broker', {}).get('name', 'alpaca')
    if broker_name == 'alpaca' and not validate_alpaca_keys(config):
        print("\n❌ Error: Alpaca API keys not configured!")
        print("Please edit config.yaml and add your Alpaca API credentials.")
        print("Get free paper trading keys at: https://alpaca.markets/\n")
        return

    # Setup logging
    logging_config = config.get('logging', {})
    setup_logger(
        log_level=logging_config.get('level', 'INFO'),
        log_file=logging_config.get('log_file'),
        console_output=logging_config.get('console_output', True)
    )
    logger = logging.getLogger(__name__)

    # Final confirmation
    mode = config['trading']['mode']
    logger.warning(f"Trading Mode: {mode.upper()}")

    if mode == 'paper':
        logger.info("✓ Paper trading mode - Using simulated money")
    else:
        logger.warning("⚠️  LIVE TRADING MODE - USING REAL MONEY!")

    # Initialize components
    try:
        # Broker
        broker_name = config.get('broker', {}).get('name', 'alpaca')
        logger.info(f"Connecting to {broker_name}...")
        broker = get_broker(config)

        # Strategy
        logger.info("Initializing strategy...")
        strategy = get_strategy(config)

        # Risk Manager
        logger.info("Setting up risk management...")
        risk_manager = RiskManager(config['risk'])

        # Performance Tracker
        logger.info("Setting up performance analytics...")
        tracker = PerformanceTracker(
            log_dir=config.get('analytics', {}).get('log_dir', 'trade_logs')
        )
        account = broker.get_account()
        tracker.set_initial_equity(account['equity'])

        # Trade Executor
        logger.info("Starting trade executor...")
        executor = TradeExecutor(
            broker=broker,
            strategy=strategy,
            risk_manager=risk_manager,
            symbols=config['trading']['symbols']
        )

        # Setup signal handlers for graceful shutdown
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)

        logger.info("=" * 60)
        logger.info("🚀 BOT IS RUNNING")
        logger.info(f"Strategy: {config['strategy']['name']}")
        logger.info(f"Symbols: {', '.join(config['trading']['symbols'])}")
        logger.info(f"Max Positions: {config['risk']['max_positions']}")
        logger.info(f"Max Position Size: ${config['trading']['max_position_size']}")
        logger.info("Press Ctrl+C to stop")
        logger.info("=" * 60)

        # Main trading loop
        iteration = 0
        while True:
            iteration += 1

            try:
                logger.debug(f"--- Iteration {iteration} ---")
                executor.run_iteration()

                # Print status every 10 iterations
                if iteration % 10 == 0:
                    status = executor.get_status()
                    logger.info(f"Status: {status['active_positions']} positions, "
                               f"Buying Power: ${status['account']['buying_power']:,.2f}, "
                               f"Daily P&L: ${status['risk_metrics']['daily_pnl']:.2f}")

            except Exception as e:
                logger.error(f"Error in trading loop: {e}", exc_info=True)

            # Sleep between iterations (5 minutes for 5-minute bars)
            time.sleep(60)  # 1 minute

    except KeyboardInterrupt:
        logger.info("\nShutdown requested...")
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
    finally:
        if executor:
            logger.info("Closing all positions before exit...")
            try:
                executor.close_all_positions(reason="Shutdown")
            except Exception as e:
                logger.error(f"Error during shutdown: {e}")

        if tracker:
            tracker.print_summary()
            tracker.save_report()

        logger.info("Bot stopped.")


if __name__ == '__main__':
    main()
