# TradeSentry - Intelligent Trading Monitor System

## Project Overview

TradeSentry is an advanced intelligent trading monitoring system (智能交易监控系统) for MetaTrader 5 that automatically manages stop-loss and take-profit levels using sophisticated market analysis and risk management algorithms.

## System Architecture

### Core Components

1. **Main System** (`tradesentry.py`)
   - Dynamic stop-loss management using ATR-based calculations
   - Market state recognition with HMM models
   - Risk control with emergency position closure
   - Breakeven functionality for profit protection
   - Hot configuration reload capability

2. **Market Scanner** (`MarketScanner.py`)
   - Real-time multi-timeframe market analysis
   - Scalping signal generation with confidence scoring
   - Technical indicator calculations (RSI, MACD, Bollinger Bands, etc.)
   - External API interface for third-party integration

3. **Configuration System** (`config.json`)
   - 280+ detailed configuration parameters
   - Hot-reload capability without system restart
   - Multiple pre-defined risk profiles (conservative, balanced, aggressive)

## Key Features

### Dynamic Stop Loss Management
- **ATR-Based Calculations**: Uses Average True Range × multiplier for dynamic SL distance
- **Market State Awareness**: Adjusts SL based on bull/bear/sideways market conditions
- **Volatility Adaptation**: Expands/contracts SL based on market volatility
- **Min/Max Constraints**: Respects configurable minimum and maximum point limits
- **MT5 Compliance**: Handles freeze zones and invalid stops automatically

### Market State Recognition
- **HMM Model**: Simplified Hidden Markov Model for market phase identification
- **Three States**: Bull market, bear market, sideways/consolidation
- **Confidence Scoring**: Provides confidence levels for state predictions
- **Adaptive Parameters**: Adjusts TP/SL multipliers based on identified market state

### Risk Management
- **Real-time Monitoring**: Tracks total portfolio P&L continuously
- **Emergency Controls**: Automatic position closure when loss limits exceeded
- **Manual Override Protection**: Tracks and respects manually modified positions
- **Configurable Thresholds**: Customizable risk limits and warning levels

### Breakeven Protection (Enhanced Static Protection)
- **Profit Threshold**: Moves SL to breakeven when minimum profit reached
- **Buffer Protection**: Adds configurable buffer above/below entry price
- **One-Time Application**: Prevents repeated breakeven adjustments
- **Triple Protection System**:
  - Breakeven application record (`breakeven_applied`)
  - Manual modification marking (`manual_modified_positions`)
  - SL history special identifier (`BREAKEVEN_` prefix)
- **Permanent Static SL**: Once breakeven is applied, SL remains static forever
- **Restart Recovery**: Automatically restores breakeven protection after system restart
- **Reset Protection**: Even `RESET_MANUAL_MODIFIED` preserves breakeven positions

## Configuration Parameters

### Connection Settings
- `MT5_LOGIN`: MetaTrader 5 account number
- `MT5_PASSWORD`: Account password
- `MT5_SERVER`: Broker server name

### Dynamic Stop Loss
- `SL_MODE`: "DYNAMIC" or "FIXED_POINTS"
- `SL_ATR_MULTIPLIER`: ATR multiplier for SL distance (default: 2.0)
- `SL_MIN_POINTS`: Minimum SL distance in points (default: 100.0)
- `SL_MAX_POINTS`: Maximum SL distance in points (default: 1000.0)
- `SL_VOLATILITY_ADJUSTMENT`: Enable/disable volatility-based adjustments

### Take Profit Settings
- `TP_ENABLED`: Enable automatic TP setting
- `TP_ATR_MULTIPLIER`: ATR multiplier for TP distance (default: 3.0)
- `TP_BULL_MULTIPLIER`: TP multiplier for bull markets (default: 1.5)
- `TP_BEAR_MULTIPLIER`: TP multiplier for bear markets (default: 0.8)

### Risk Control
- `RISK_CONTROL_ENABLED`: Enable risk monitoring
- `MAX_TOTAL_LOSS`: Maximum allowed total loss in USD
- `FORCE_CLOSE_ALL_ON_LOSS`: Auto-close all positions when limit reached

### Market Analysis
- `MARKET_ANALYSIS_ENABLED`: Enable HMM market state analysis
- `STATE_UPDATE_INTERVAL`: Market state update frequency (in cycles)
- `MIN_CONFIDENCE_THRESHOLD`: Minimum confidence for state changes

## Usage Instructions

### Initial Setup
1. Configure MT5 connection settings in `config.json`
2. Set risk parameters (`MAX_TOTAL_LOSS`, etc.)
3. Adjust SL/TP multipliers based on trading strategy
4. Test with `DRY_RUN: true` before live trading

### Running the System
```bash
# Start TradeSentry
python tradesentry.py

# Run Market Scanner (standalone)
python MarketScanner.py XAUUSD          # Single analysis
python MarketScanner.py --quick XAUUSD  # Quick signal
python MarketScanner.py --monitor XAUUSD 5  # Real-time monitoring
```

### Configuration Profiles
The system includes pre-configured risk profiles:

**Conservative**
- SL_ATR_MULTIPLIER: 2.5
- TP_ATR_MULTIPLIER: 4.0
- BREAKEVEN_MIN_PROFIT: 10.0
- MAX_TOTAL_LOSS: 30.0

**Balanced**
- SL_ATR_MULTIPLIER: 2.0
- TP_ATR_MULTIPLIER: 3.0
- BREAKEVEN_MIN_PROFIT: 5.0
- MAX_TOTAL_LOSS: 50.0

**Aggressive**
- SL_ATR_MULTIPLIER: 1.5
- TP_ATR_MULTIPLIER: 2.5
- BREAKEVEN_MIN_PROFIT: 3.0
- MAX_TOTAL_LOSS: 80.0

## File Structure

```
TradeSentry/
├── tradesentry.py              # Main system
├── MarketScanner.py            # Market analysis module
├── config.json                 # Configuration file
├── manual_modified_positions.json  # Tracking file (auto-generated)
├── market_model_data.json      # HMM model data (auto-generated)
└── CLAUDE.md                   # This documentation
```

## Dependencies

```python
# Core dependencies
import MetaTrader5 as mt5
import numpy as np
import pandas as pd
import talib  # Technical Analysis Library

# Standard libraries
import json
import time
import datetime
import warnings
from typing import Dict, List, Tuple, Optional
from enum import Enum
```

## Development Notes

### Code Organization
- **Defensive Security**: System is designed for legitimate trading automation only
- **Error Handling**: Comprehensive exception handling throughout
- **Logging**: Detailed logging with timestamps for all operations
- **Hot Reload**: Configuration changes apply without restart

### Key Classes
- `MarketState`: Enum for bull/bear/sideways states
- `HMMConfig`: Configuration for Hidden Markov Model
- `SimpleHMM`: Simplified HMM implementation for market state recognition
- `MarketAnalyzer`: Core market analysis functionality
- `ScalpingConfig`: Configuration for short-term trading signals
- `MarketScanner`: Main market scanning and signal generation class

### Important Functions
- `calculate_dynamic_sl_distance()`: Core SL calculation logic
- `calculate_dynamic_tp_distance()`: Core TP calculation logic
- `make_target_sl_dynamic()`: Main SL determination function
- `should_apply_breakeven()`: Breakeven logic implementation
- `close_all_positions()`: Emergency position closure
- `watchdog_loop()`: Main monitoring loop

## Troubleshooting

### Common Issues
1. **MT5 Connection**: Verify login credentials and server name
2. **Invalid Stops**: System automatically handles freeze zones
3. **Configuration Errors**: Check JSON syntax in config.json
4. **Permission Issues**: Ensure MT5 allows automated trading

### Debug Settings
- Set `DEBUG_SL_CALCULATION: true` for detailed SL calculations
- Set `DEBUG_MARKET_STATE: true` for market analysis details
- Set `DRY_RUN: true` for testing without actual trades
- Set `LOG_LEVEL: "DEBUG"` for maximum verbosity

### Performance Optimization
- Adjust `POLL_INTERVAL` for faster/slower monitoring
- Modify `STATE_UPDATE_INTERVAL` for market analysis frequency
- Use `SYMBOL_LIKE` filter to monitor specific instruments only

## Security Considerations

- Configuration file contains sensitive login credentials
- Use appropriate file permissions to protect config.json
- Consider using environment variables for sensitive data
- Regular backup of configuration and tracking files
- Monitor system logs for unusual activity

## Version History

- v1.0: Basic version
- v1.1: Added market state analysis
- v1.2: Added breakeven functionality
- v1.3: Fixed breakeven override issues
- v1.4: Added detailed parameter documentation

## Support Commands

For testing and validation:
```bash
# Lint check (if available)
npm run lint  # or appropriate linting command for Python

# Type checking (if using mypy)
mypy tradesentry.py

# Run tests (if test suite exists)
pytest tests/
```

Last Updated: 2025-09-27