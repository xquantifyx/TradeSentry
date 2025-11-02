# Daily Points Tracker - Quick Guide

## 📊 What It Does

**DailyPointsTracker** calculates how many points a symbol has moved from today's open to the current moment. Perfect for:

- 📈 Tracking intraday price movement
- 🎯 Identifying trading opportunities
- 📉 Understanding daily volatility
- ⚡ Quick market overview

---

## 🚀 Quick Start

### Single Query (Detailed)
```bash
python DailyPointsTracker.py XAUUSD
```

### Single Query (Simple)
```bash
python DailyPointsTracker.py XAUUSD simple
```

### Real-Time Monitoring
```bash
python DailyPointsTracker.py --monitor XAUUSD 5 detailed
```

### Compact Monitoring
```bash
python DailyPointsTracker.py -m XAUUSD 10 simple
```

---

## 📖 Output Examples

### Detailed Mode Output:

```
================================================================================
  今日点数变化追踪 - XAUUSD
================================================================================

交易日期: 2025-10-22
开盘时间: 00:00:00
当前时间: 14:35:22
已交易: 14小时35分钟

价格变化:
  开盘价:  2638.50
  当前价:  2651.20
  买价:    2651.10
  卖价:    2651.30
  最高价:  2655.80
  最低价:  2635.20

点数统计:
  当前变化: +127.0 点 ↑
           [████████████████████████░░░░░░░░░░░░░░░░]
  最高涨至: +173.0 点 ↑
  最低跌至: -33.0 点 ↓
  震荡幅度: 206.0 点

百分比变化: +0.481%

趋势分析:
  温和上涨
  当前位于今日范围的 78% 位置
  ⚠ 接近今日高点，注意回调风险
```

### Simple Mode Output:

```
XAUUSD: ↑ +127.0 points (+0.481%)
开盘: 2638.50 → 当前: 2651.20
```

---

## 🎯 Use Cases

### 1. Morning Check
```bash
# Check how market opened
python DailyPointsTracker.py XAUUSD
```
**Use:** See if gap up/down, decide trading strategy

### 2. Intraday Monitoring
```bash
# Monitor every 30 seconds during active trading
python DailyPointsTracker.py -m XAUUSD 30 simple
```
**Use:** Quick glance at market direction

### 3. Multi-Symbol Dashboard
```bash
# Check multiple symbols (run in separate terminals)
python DailyPointsTracker.py -m XAUUSD 10 simple
python DailyPointsTracker.py -m EURUSD 10 simple
python DailyPointsTracker.py -m GBPUSD 10 simple
```
**Use:** Track correlation and relative strength

### 4. End of Day Review
```bash
# Before market close
python DailyPointsTracker.py XAUUSD detailed
```
**Use:** Analyze today's range and position

---

## 📊 Understanding the Metrics

### Points Moved
- **Positive (+)**: Price is above open (bullish)
- **Negative (-)**: Price is below open (bearish)
- **~0**: Trading flat/sideways

### Position in Daily Range
- **>80%**: Near high - potential reversal risk
- **50-80%**: Upper range - bullish control
- **20-50%**: Lower range - bearish pressure
- **<20%**: Near low - potential bounce

### Typical Daily Ranges

| Symbol | Normal Range | High Volatility |
|--------|--------------|-----------------|
| XAUUSD | 150-250 pts | 300+ pts |
| EURUSD | 50-80 pips | 120+ pips |
| GBPUSD | 70-100 pips | 150+ pips |
| USDJPY | 60-90 pips | 130+ pips |

---

## 💡 Trading Strategies

### Strategy 1: Range Fade
```
If points_moved > +200 and position > 85%:
  → Look for SELL signal (MarketScanner)
  → Fade the extreme

If points_moved < -200 and position < 15%:
  → Look for BUY signal (MarketScanner)
  → Buy the dip
```

### Strategy 2: Trend Follow
```
If points_moved > +100 and still at <60% of range:
  → Look for BUY pullbacks
  → Room to run higher

If points_moved < -100 and still at >40% of range:
  → Look for SELL rallies
  → Room to fall further
```

### Strategy 3: Breakout Confirm
```
If total_range > 250 and expanding:
  → High volatility day
  → Wait for clear direction
  → Trade breakouts only

If total_range < 100 after 8+ hours:
  → Low volatility, coiling
  → Prepare for breakout
  → Watch for expansion
```

---

## 🔗 Integration with MarketScanner

### Combined Analysis Workflow:

**Step 1:** Check daily points
```bash
python DailyPointsTracker.py XAUUSD
```
→ See: +150 points, at 65% of range

**Step 2:** Get trading signal
```bash
python MarketScanner.py -p XAUUSD
```
→ Signal: BUY, Win Prob: 72%

**Step 3:** Make decision
- Points: +150 (bullish day)
- Position: 65% (not extreme)
- Signal: BUY with 72% win rate
- **Action:** ✓ Take the BUY

---

## 🔧 Advanced Usage

### Custom Refresh Rate
```bash
# Ultra-fast updates (scalping)
python DailyPointsTracker.py -m XAUUSD 1 simple

# Slow updates (swing trading)
python DailyPointsTracker.py -m XAUUSD 60 detailed
```

### Log to File
```bash
# Windows
python DailyPointsTracker.py XAUUSD > daily_log.txt

# Append mode
python DailyPointsTracker.py XAUUSD >> daily_log.txt
```

### Scheduled Checks
Create a batch file `check_points.bat`:
```batch
@echo off
echo Daily Points Check - %date% %time%
python DailyPointsTracker.py XAUUSD simple
pause
```

Run hourly via Task Scheduler

---

## 📱 Python Integration

### Use in Your Scripts:

```python
from DailyPointsTracker import DailyPointsTracker

# Create tracker
tracker = DailyPointsTracker("XAUUSD")

# Get data
data = tracker.get_daily_movement()

# Access values
print(f"Points moved: {data['points_moved']}")
print(f"Direction: {data['direction']}")
print(f"Range: {data['total_range']}")

# Make trading decision
if data['points_moved'] > 200 and data['direction'] == 'UP':
    print("Strong bullish day - look for pullback to buy")

tracker.close()
```

### Combine with MarketScanner:

```python
from DailyPointsTracker import DailyPointsTracker
from MarketScanner import MarketScanner

# Check daily movement
tracker = DailyPointsTracker("XAUUSD")
daily_data = tracker.get_daily_movement()

# Get trading signal
scanner = MarketScanner("XAUUSD")
signal_data = scanner.scan()

# Combined logic
if (daily_data['points_moved'] > 0 and
    signal_data['signal']['direction'] == 'BUY' and
    signal_data['signal']['win_probability'] >= 70):

    print("✓ Strong BUY setup:")
    print(f"  Daily: +{daily_data['points_moved']} points")
    print(f"  Signal: {signal_data['signal']['win_probability']}% win rate")
    print(f"  R/R: {signal_data['signal']['risk_reward_ratio']}:1")

tracker.close()
scanner.close()
```

---

## 📊 Example Daily Trading Routine

### 8:00 AM - Market Open
```bash
python DailyPointsTracker.py XAUUSD
```
**Check:** Gap? Opening range? Set alerts

### 10:00 AM - Mid-Morning
```bash
python DailyPointsTracker.py XAUUSD
python MarketScanner.py -p XAUUSD
```
**Look for:** First trade opportunity

### 2:00 PM - Afternoon
```bash
python DailyPointsTracker.py XAUUSD
```
**Check:** Still room to move? Near extremes?

### 4:00 PM - Late Day
```bash
python DailyPointsTracker.py XAUUSD
```
**Decide:** Close positions or hold overnight?

---

## 🎨 Color Coding

- **Green (↑)**: Price above open (bullish)
- **Red (↓)**: Price below open (bearish)
- **Yellow (→)**: Flat/neutral
- **Cyan**: Information
- **Gray**: Secondary info

---

## ⚡ Performance Tips

1. **Cache Data**: Script caches M1 data for range calculation
2. **Fast Updates**: Use simple mode for <5 second intervals
3. **Multiple Symbols**: Run separate instances per symbol
4. **Memory**: Monitor mode uses minimal memory

---

## 🔍 Troubleshooting

### Issue: "MT5初始化失败"
**Fix:**
- Open MT5 first
- Enable AutoTrading
- Check Tools → Options → Expert Advisors

### Issue: "无法获取今日开盘价"
**Fix:**
- Check symbol name (XAUUSD vs XAUUSDm)
- Verify symbol is in Market Watch
- Ensure broker provides daily data

### Issue: Range showing 0
**Fix:**
- Wait for market to move
- Check if market is open
- Try different timeframe data

---

## 📝 Command Reference

```
Usage: python DailyPointsTracker.py [SYMBOL] [MODE]
       python DailyPointsTracker.py --monitor [SYMBOL] [INTERVAL] [MODE]

Arguments:
  SYMBOL    - Trading symbol (default: XAUUSD)
  MODE      - simple or detailed (default: detailed)
  INTERVAL  - Update interval in seconds (default: 5)

Flags:
  --monitor, -m  - Real-time monitoring mode
  --help, -h     - Show help message

Examples:
  python DailyPointsTracker.py
  python DailyPointsTracker.py EURUSD simple
  python DailyPointsTracker.py -m XAUUSD 10 detailed
```

---

## 🎯 Quick Reference Card

```
┌─────────────────────────────────────────┐
│  DAILY POINTS TRACKER                   │
├─────────────────────────────────────────┤
│ COMMANDS:                               │
│  Single check:                          │
│    python DailyPointsTracker.py XAUUSD  │
│                                         │
│  Monitor:                               │
│    python DailyPointsTracker.py -m      │
│           XAUUSD 5 detailed             │
│                                         │
│ INTERPRETATION:                         │
│  +200 pts → Strong bullish day          │
│  -200 pts → Strong bearish day          │
│  <50 pts  → Choppy/ranging              │
│                                         │
│  Position >80% → Near high              │
│  Position <20% → Near low               │
└─────────────────────────────────────────┘
```

---

**Happy Trading! 📊**

Remember: Points moved tells you the market's intent - use it to align your trades with the daily trend!
