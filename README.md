# Daytrading Bot

**⚠️ FOR EDUCATIONAL PURPOSES ONLY ⚠️**

A comprehensive algorithmic trading bot with multiple strategies, risk management, and backtesting capabilities.

## ⚠️ CRITICAL WARNINGS

**READ THIS BEFORE USING:**

1. **NO GUARANTEES**: This bot CANNOT guarantee profits. No trading system can predict markets perfectly.

2. **HIGH RISK**: Daytrading is extremely risky. Studies show that **95%+ of daytraders lose money** over time.

3. **POSSIBLE TOTAL LOSS**: You can lose all the money you invest. Never trade with money you can't afford to lose completely.

4. **PAPER TRADING FIRST**: ALWAYS start with paper (simulated) trading. Test for weeks/months before even considering real money.

5. **NOT INVESTMENT ADVICE**: This software is for educational purposes only. It is not financial advice.

6. **YOUR RESPONSIBILITY**: You are solely responsible for any losses incurred using this software.

7. **BUGS EXIST**: This code may contain bugs that could result in unexpected behavior and losses.

## Features

- **Multiple Trading Strategies**:
  - Momentum RSI Strategy (RSI + MACD)
  - Mean Reversion Strategy (Bollinger Bands)
  - Breakout Strategy (Moving Averages + Volume)

- **Comprehensive Risk Management**:
  - Position sizing based on account value
  - Stop-loss and take-profit automation
  - Daily loss limits
  - Maximum position limits

- **Technical Indicators**:
  - RSI, MACD, Moving Averages
  - Bollinger Bands, ATR, ADX
  - Stochastic, VWAP, OBV
  - And more...

- **Backtesting Engine**:
  - Test strategies on historical data
  - Performance metrics (Sharpe ratio, win rate, max drawdown)
  - Equity curve visualization

- **Broker Integration**:
  - Alpaca API support (paper and live trading)
  - Real-time market data
  - Order management

## Project Structure

```
daytrading-bot/
├── src/
│   ├── broker/           # Broker API integration (Alpaca)
│   ├── indicators/       # Technical indicators
│   ├── strategies/       # Trading strategies
│   ├── risk/            # Risk management
│   ├── backtesting/     # Backtesting engine
│   ├── execution/       # Trade execution
│   └── utils/           # Utilities and logging
├── main.py              # Main trading bot
├── backtest.py          # Backtesting script
├── config.example.yaml  # Configuration template
└── requirements.txt     # Python dependencies
```

## Installation

### 1. Clone the Repository

```bash
git clone <your-repo-url>
cd daytrading-bot
```

### 2. Install Python Dependencies

```bash
pip install -r requirements.txt
```

**Requirements:**
- Python 3.8+
- pandas, numpy
- alpaca-trade-api
- ta (technical analysis)
- matplotlib
- pyyaml
- coloredlogs

### 3. Get Alpaca API Keys

1. Sign up for a **FREE** paper trading account at [Alpaca](https://alpaca.markets/)
2. Navigate to your [API keys page](https://app.alpaca.markets/paper/dashboard/overview)
3. Generate new API keys for **paper trading**

**IMPORTANT**: Use paper trading keys, NOT live trading keys!

### 4. Configure the Bot

```bash
cp config.example.yaml config.yaml
```

Edit `config.yaml` and add your Alpaca API keys:

```yaml
alpaca:
  api_key: "YOUR_PAPER_TRADING_KEY_HERE"
  api_secret: "YOUR_PAPER_TRADING_SECRET_HERE"
  base_url: "https://paper-api.alpaca.markets"  # Paper trading
```

**DO NOT commit config.yaml** - it's in .gitignore for security.

## Usage

### Backtesting (RECOMMENDED FIRST STEP)

Test strategies on historical data before live/paper trading:

```bash
python backtest.py
```

This will:
- Download historical data for configured symbols
- Run the strategy against past data
- Show performance metrics
- Generate equity curve charts in `backtest_results/`

**Analyze backtest results carefully!** If the strategy loses money in backtesting, it will likely lose money in real trading.

### Paper Trading

Run the bot with simulated money:

```bash
python main.py
```

**What happens:**
- Bot connects to Alpaca paper trading
- Scans symbols for trading signals
- Executes trades with simulated money
- Manages positions with stop-loss/take-profit
- Logs all activity to console and file

**Paper trading is 100% safe** - it uses fake money to simulate real trading.

### Live Trading (DANGEROUS - NOT RECOMMENDED)

**⚠️ DO NOT USE LIVE TRADING UNLESS YOU:**
- Have extensively tested with paper trading for months
- Fully understand the risks
- Can afford to lose 100% of the capital
- Have reviewed and understand all the code

To enable live trading (at your own risk):

1. Get live trading API keys from Alpaca
2. Update `config.yaml`:
   ```yaml
   alpaca:
     base_url: "https://api.alpaca.markets"  # Live trading
   trading:
     mode: "live"
   ```

## Configuration

Key configuration options in `config.yaml`:

### Trading Settings

```yaml
trading:
  mode: "paper"  # paper or live
  symbols:       # Stocks to trade
    - "SPY"
    - "QQQ"
  max_position_size: 1000  # Max $ per position
```

### Risk Management

```yaml
risk:
  stop_loss_pct: 0.02      # 2% stop loss
  take_profit_pct: 0.04    # 4% take profit
  max_daily_loss: 500      # Stop if lose $500/day
  max_positions: 5         # Max concurrent positions
```

### Strategy Selection

```yaml
strategy:
  name: "momentum_rsi"  # momentum_rsi, mean_reversion, or breakout
  indicators:
    rsi_period: 14
    rsi_oversold: 30
    rsi_overbought: 70
```

## Available Strategies

### 1. Momentum RSI Strategy

Combines RSI oversold/overbought levels with MACD crossovers.

- **Buy**: RSI < 30 AND MACD bullish crossover
- **Sell**: RSI > 70 AND MACD bearish crossover

### 2. Mean Reversion Strategy

Uses Bollinger Bands to identify price extremes.

- **Buy**: Price touches lower Bollinger Band + RSI oversold
- **Sell**: Price touches upper Bollinger Band + RSI overbought
- **Exit**: Price returns to middle band

### 3. Breakout Strategy

Identifies breakouts from consolidation with volume confirmation.

- **Buy**: Price breaks above resistance (SMA) with high volume
- **Sell**: Price breaks below support (SMA) with high volume
- **Exit**: Price crosses back through fast SMA

## Risk Management Features

1. **Position Sizing**: Automatically calculates safe position size based on:
   - Account equity
   - Stop loss distance
   - Maximum risk per trade

2. **Stop Loss**: Automatically closes losing positions at -2% (configurable)

3. **Take Profit**: Automatically takes profits at +4% (configurable)

4. **Daily Loss Limit**: Stops trading if daily losses exceed threshold

5. **Position Limit**: Limits number of concurrent positions to manage risk

## Logs

Logs are saved to `logs/trading.log` with:
- All trades (entries and exits)
- P&L for each trade
- Risk management decisions
- Errors and warnings

## Backtesting Metrics

The backtest engine provides:

- **Total Return**: Overall profit/loss percentage
- **Win Rate**: Percentage of profitable trades
- **Sharpe Ratio**: Risk-adjusted returns
- **Max Drawdown**: Largest peak-to-trough decline
- **Profit Factor**: Gross profit / gross loss
- **Average Win/Loss**: Average P&L per trade

## Troubleshooting

### "Config file not found"
- Copy `config.example.yaml` to `config.yaml`

### "Alpaca API keys not configured"
- Edit `config.yaml` and add your API keys
- Make sure you're using paper trading keys from https://alpaca.markets/

### "No data returned for symbol"
- Check that the symbol is valid
- Ensure market hours or sufficient historical data exists
- Try a different symbol (SPY, QQQ are very liquid)

### "Daily loss limit reached"
- The bot has hit the max daily loss limit
- This is a safety feature to prevent excessive losses
- Review what went wrong before continuing

## Development

### Adding a New Strategy

1. Create a new file in `src/strategies/`
2. Inherit from `BaseStrategy`
3. Implement `add_indicators()` and `generate_signal()`
4. Add to strategy factory in `main.py`

Example:

```python
from .base_strategy import BaseStrategy

class MyStrategy(BaseStrategy):
    def add_indicators(self, data):
        # Add your indicators
        return data

    def generate_signal(self, data):
        # Return 'buy', 'sell', or 'hold'
        return 'hold'
```

### Adding a New Indicator

Add to `src/indicators/technical_indicators.py`:

```python
@staticmethod
def my_indicator(data: pd.Series, period: int) -> pd.Series:
    # Your indicator logic
    return result
```

## Performance Optimization

- Adjust `time.sleep()` in `main.py` for scan frequency
- Use higher timeframes (15Min, 1Hour) for less frequent trading
- Reduce number of symbols to scan
- Optimize indicator periods for your timeframe

## FAQ

**Q: Can this bot make me rich?**
A: No. The vast majority of daytraders lose money.

**Q: What's the expected return?**
A: There is no guaranteed return. You can lose everything.

**Q: Should I use my life savings?**
A: Absolutely not. Only use money you can afford to lose completely.

**Q: Is this better than buy-and-hold?**
A: Historically, buy-and-hold index investing outperforms 95%+ of active traders.

**Q: Why build this then?**
A: For education, learning Python, understanding markets, and algorithmic trading concepts.

**Q: Can I trust the backtests?**
A: Backtests can overfit to past data. Past performance does NOT guarantee future results.

## Legal Disclaimer

This software is provided "as is", without warranty of any kind, express or implied, including but not limited to the warranties of merchantability, fitness for a particular purpose and noninfringement.

In no event shall the authors or copyright holders be liable for any claim, damages or other liability, whether in an action of contract, tort or otherwise, arising from, out of or in connection with the software or the use or other dealings in the software.

**You acknowledge that:**
- Trading involves substantial risk of loss
- You may lose all invested capital
- Past performance does not guarantee future results
- This software is for educational purposes only
- You use this software entirely at your own risk
- The authors are not financial advisors
- This is not financial advice

## Resources

- [Alpaca Documentation](https://alpaca.markets/docs/)
- [Technical Analysis Library](https://technical-analysis-library-in-python.readthedocs.io/)
- [Investopedia - Technical Indicators](https://www.investopedia.com/terms/t/technicalindicator.asp)

## License

MIT License - See LICENSE file

## Contributing

Feel free to open issues or submit pull requests for:
- Bug fixes
- New strategies
- New indicators
- Documentation improvements
- Performance optimizations

**Remember**: Any contribution should maintain the educational focus and include appropriate risk warnings.

---

**Final Warning**: This is an educational project. Real trading with real money is extremely risky. Most people who daytrade lose money. Please be responsible and only use paper trading.
