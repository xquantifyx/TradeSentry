# MarketScanner Quick Start Guide

## 🚀 Quick Commands

### Most Used Commands:

```bash
# Professional analysis with win probability (RECOMMENDED)
python MarketScanner.py -p XAUUSD

# Quick signal only
python MarketScanner.py --quick XAUUSD

# Real-time monitoring with full details
python MarketScanner.py --monitor XAUUSD 5 professional

# Real-time monitoring compact mode
python MarketScanner.py --monitor XAUUSD 5 simple
```

---

## 📖 Understanding the Output

### Win Probability Bar
```
78.5% [████████████████░░░░]
```
- **Green bar** fills based on probability (0-100%)
- **78.5%** = Strong setup
- Look for **65%+** for good trades

### Action Signals
- **↑ STRONG BUY ↑** = Very bullish (4+ indicators)
- **↑ BUY ↑** = Bullish (2-3 indicators)
- **⊙ WAIT** = No clear signal
- **↓ SELL ↓** = Bearish (2-3 indicators)
- **↓ STRONG SELL ↓** = Very bearish (4+ indicators)

### Risk/Reward Ratio
```
Risk/Reward: 2.33:1
```
- **2.0+** = Excellent
- **1.5-2.0** = Good
- **<1.5** = Poor (avoid)

### Risk Level
- **LOW** = Signal aligns with trend
- **MEDIUM** = Mixed conditions
- **HIGH** = Counter-trend or sideways

---

## ✅ Trade Decision Checklist

Before entering a trade, check:

1. ✓ Win probability **≥ 65%**
2. ✓ Risk/Reward **≥ 1.5:1**
3. ✓ Spread = **Good**
4. ✓ Volatility = **NORMAL** (avoid HIGH)
5. ✓ At least **3+ reasons** listed
6. ✓ Recommendation = **FAVORABLE**

**Example Good Setup:**
```
Win Probability: 78.5% ✓
Risk/Reward: 2.33:1 ✓
Spread: Good ✓
3+ Reasons: Yes ✓
Recommendation: FAVORABLE ✓
→ TAKE THE TRADE
```

**Example Bad Setup:**
```
Win Probability: 52.0% ✗
Risk/Reward: 1.2:1 ✗
Spread: Too Wide ✗
Recommendation: UNFAVORABLE ✗
→ SKIP THE TRADE
```

---

## 🎯 Position Sizing Guide

| Win Probability | Risk % | Example ($10K account) |
|-----------------|--------|------------------------|
| 75-90% | 2-3% | $200-300 |
| 65-74% | 1.5-2% | $150-200 |
| 55-64% | 1% | $100 |
| <55% | 0% | No trade |

**Formula:**
```
Position Size = (Account × Risk%) / Stop Loss Points
```

**Example:**
- Account: $10,000
- Win Prob: 78% → Risk 2.5% = $250
- Stop Loss: 73 points
- Position: $250 / 73 = **$3.42 per point**

---

## 📊 Common Patterns

### Pattern 1: Trend Pullback (High Probability)
```
Trend: UPTREND
Signal: BUY
Reasons:
  • 上升趋势回调
  • RSI超卖
  • EMA支撑
Win Prob: 75-85%
```
**Action:** Strong buy on pullback to support

### Pattern 2: Reversal at Extreme (Moderate Probability)
```
Trend: SIDEWAYS/DOWNTREND
Signal: BUY
Reasons:
  • RSI超卖(25)
  • Stoch超卖金叉
  • 触及布林带下轨
Win Prob: 60-70%
```
**Action:** Cautious buy, tight stop

### Pattern 3: Counter-Trend (Low Probability)
```
Trend: STRONG_DOWNTREND
Signal: BUY
Reasons:
  • RSI超卖
Win Prob: 35-50%
```
**Action:** AVOID - fighting the trend

---

## 🔴 Red Flags - When NOT to Trade

Skip the trade if you see:

❌ Win Probability < 55%
❌ Risk/Reward < 1.5:1
❌ Spread: Too Wide
❌ Volatility: HIGH
❌ Only 1-2 reasons listed
❌ Recommendation: UNFAVORABLE
❌ Counter-trend signal (trend vs signal mismatch)

---

## 💡 Pro Tips

1. **Best Time to Scan:**
   - London/NY session overlap (13:00-17:00 GMT)
   - Avoid news events

2. **Multiple Timeframe Confirmation:**
   ```bash
   # Check M5 for entry
   python MarketScanner.py -p XAUUSD

   # Verify with M15 trend (manual check in MT5)
   ```

3. **Monitor Mode for Alerts:**
   ```bash
   # Run in background, watch for signals
   python MarketScanner.py --monitor XAUUSD 10 simple
   ```

4. **Combine with Price Action:**
   - Scanner gives direction + probability
   - You confirm with chart patterns
   - Enter at specific price levels

5. **Track Your Win Rate:**
   - Log each trade with predicted probability
   - Compare actual results
   - Adjust filters if needed

---

## 🔧 Troubleshooting

### Problem: "MT5初始化失败"
**Solution:**
1. Open MT5 first
2. Enable "Algo Trading" button
3. Check config.json credentials

### Problem: Colors not showing
**Solution:**
- Use Windows Terminal or modern terminal
- Standard cmd.exe may not show colors properly

### Problem: "无法获取市场数据"
**Solution:**
1. Check internet connection
2. Verify symbol name (XAUUSD vs XAUUSDm)
3. Ensure symbol is visible in MT5

### Problem: Always shows "WAIT"
**Solution:**
- Normal in sideways/choppy markets
- Try different symbol
- Check during active trading hours

---

## 📱 Integration Examples

### Use in Python Script:
```python
from MarketScanner import MarketScanner
import json

scanner = MarketScanner("XAUUSD")
result = scanner.scan()

if result['signal']['win_probability'] >= 70:
    print("HIGH PROBABILITY SETUP!")
    print(f"Direction: {result['signal']['direction']}")
    print(f"Entry: {result['signal']['entry_price']}")
    print(f"SL: {result['signal']['stop_loss']}")
    print(f"TP: {result['signal']['take_profit']}")

scanner.close()
```

### Use with TradeSentry:
The scanner is already integrated! TradeSentry uses it for market state analysis.

---

## 📈 Performance Expectations

**Realistic Win Rates:**

| Predicted | Actual (typical) |
|-----------|------------------|
| 80-90% | 65-75% |
| 70-79% | 60-70% |
| 60-69% | 55-65% |
| 50-59% | 45-55% |

**Why lower?**
- Slippage
- Spread costs
- Emotional execution
- Market randomness

**Still valuable** because:
- Filters bad setups
- Ranks trade quality
- Improves edge over random entry

---

## 🎓 Learning Path

**Week 1:** Understand the output
- Run scanner 10x per day
- Note what each metric means
- Don't trade yet, just observe

**Week 2:** Pattern recognition
- Identify high vs low probability setups
- Note market conditions when signals appear
- Paper trade recommended signals

**Week 3:** Real trading (small size)
- Trade only 70%+ probability setups
- Track results vs predictions
- Adjust confidence over time

**Week 4+:** Optimization
- Find your sweet spot (maybe 65%+ works for you)
- Combine with your existing strategy
- Scale up gradually

---

## 📞 Quick Reference Card

```
┌─────────────────────────────────────────┐
│  MARKETSCANNER QUICK REFERENCE          │
├─────────────────────────────────────────┤
│ MINIMUM REQUIREMENTS:                   │
│  • Win Probability: ≥ 65%               │
│  • Risk/Reward: ≥ 1.5:1                 │
│  • Spread: Good                         │
│  • Reasons: 3+                          │
│                                         │
│ POSITION SIZING:                        │
│  75-90%: Risk 2-3%                      │
│  65-74%: Risk 1.5-2%                    │
│  55-64%: Risk 1%                        │
│  <55%: No trade                         │
│                                         │
│ COMMANDS:                               │
│  -p SYMBOL     Professional output      │
│  --quick       Fast signal only         │
│  --monitor     Real-time monitoring     │
└─────────────────────────────────────────┘
```

---

**Happy Trading! 📈**

Remember: The best trade is often the one you don't take. Wait for high-probability setups!
