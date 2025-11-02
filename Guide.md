# TradeSentry Setup Guide - Virtual Environment

This guide will help you set up a Python virtual environment for the TradeSentry project to ensure clean dependency management and avoid conflicts with other Python projects.

## Why Use Virtual Environments?

Virtual environments create isolated Python environments that:
- Keep project dependencies separate from system Python
- Prevent version conflicts between different projects
- Allow easy reproduction of the development environment
- Make dependency management cleaner and more reliable

## Prerequisites

- Python 3.8 or higher installed on your system
- Command line access (Command Prompt, PowerShell, or Terminal)

## Method 1: Using venv (Recommended)

### Windows

1. **Navigate to the project directory:**
   ```cmd
   cd D:\c0ding\QuantNova\TradeSentry
   ```

2. **Create a virtual environment:**
   ```cmd
   python -m venv venv
   ```

3. **Activate the virtual environment:**
   ```cmd
   venv\Scripts\activate
   ```

4. **Verify activation (you should see `(venv)` in your prompt):**
   ```cmd
   where python
   ```

5. **Install dependencies:**
   ```cmd
   pip install -r requirements.txt
   ```

### Linux/macOS

1. **Navigate to the project directory:**
   ```bash
   cd /path/to/TradeSentry
   ```

2. **Create a virtual environment:**
   ```bash
   python3 -m venv venv
   ```

3. **Activate the virtual environment:**
   ```bash
   source venv/bin/activate
   ```

4. **Verify activation:**
   ```bash
   which python
   ```

5. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

## Method 2: Using conda (Alternative)

If you have Anaconda or Miniconda installed:

1. **Create a new conda environment:**
   ```bash
   conda create -n tradesentry python=3.9
   ```

2. **Activate the environment:**
   ```bash
   conda activate tradesentry
   ```

3. **Install pip dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

## Special Installation Notes

### TA-Lib Installation

TA-Lib requires special installation steps depending on your operating system:

#### Windows
1. **Option A: Using pip (try first):**
   ```cmd
   pip install TA-Lib
   ```

2. **Option B: If pip fails, download pre-compiled wheel:**
   - Visit: https://www.lfd.uci.edu/~gohlke/pythonlibs/#ta-lib
   - Download the appropriate .whl file for your Python version
   - Install: `pip install TA_Lib-0.4.25-cp39-cp39-win_amd64.whl`

#### Linux (Ubuntu/Debian)
```bash
# Install system dependencies first
sudo apt-get update
sudo apt-get install build-essential wget

# Download and compile TA-Lib C library
wget http://prdownloads.sourceforge.net/ta-lib/ta-lib-0.4.0-src.tar.gz
tar -xzf ta-lib-0.4.0-src.tar.gz
cd ta-lib/
./configure --prefix=/usr
make
sudo make install

# Install Python wrapper
pip install TA-Lib
```

#### macOS
```bash
# Using Homebrew
brew install ta-lib

# Then install Python wrapper
pip install TA-Lib
```

### MetaTrader5 Package

The MetaTrader5 package works best on Windows. For Linux/macOS users:
- Consider using Wine to run MT5
- Or use the package for API access only (without the full MT5 terminal)

## Verification

After installation, verify your setup:

```python
# Create a test file: test_imports.py
import MetaTrader5 as mt5
import numpy as np
import pandas as pd
import talib
import json
import datetime

print("All imports successful!")
print(f"NumPy version: {np.__version__}")
print(f"Pandas version: {pd.__version__}")
print(f"MetaTrader5 version: {mt5.__version__}")
```

Run the test:
```bash
python test_imports.py
```

## Deactivating the Environment

When you're done working on the project:

**For venv:**
```bash
deactivate
```

**For conda:**
```bash
conda deactivate
```

## Environment Management Tips

### Updating Dependencies
```bash
# Activate environment first
pip install --upgrade -r requirements.txt
```

### Freezing Current Environment
```bash
pip freeze > requirements_frozen.txt
```

### Removing the Environment

**For venv:**
```bash
# Simply delete the venv folder
rm -rf venv  # Linux/macOS
rmdir /s venv  # Windows
```

**For conda:**
```bash
conda env remove -n tradesentry
```

## IDE Configuration

### VS Code
1. Open the project folder in VS Code
2. Press `Ctrl+Shift+P` (or `Cmd+Shift+P` on macOS)
3. Type "Python: Select Interpreter"
4. Choose the interpreter from your virtual environment:
   - `./venv/Scripts/python.exe` (Windows)
   - `./venv/bin/python` (Linux/macOS)

### PyCharm
1. File → Settings → Project → Python Interpreter
2. Click the gear icon → Add
3. Select "Existing environment"
4. Browse to your virtual environment's Python executable

## Troubleshooting

### Common Issues

1. **"pip is not recognized"**
   - Ensure Python is in your PATH
   - Try `python -m pip` instead of `pip`

2. **TA-Lib installation fails**
   - Follow the special installation instructions above
   - Check your Python architecture (32-bit vs 64-bit)

3. **MetaTrader5 import fails**
   - Ensure you're on Windows or have Wine configured
   - Try reinstalling: `pip uninstall MetaTrader5 && pip install MetaTrader5`

4. **Virtual environment not activating**
   - Check file permissions
   - Try creating a new environment with a different name

### Getting Help

If you encounter issues:
1. Check the error message carefully
2. Ensure all prerequisites are met
3. Try recreating the virtual environment
4. Consult the official documentation for specific packages

## Project Workflow

1. **Start working:**
   ```bash
   cd D:\c0ding\QuantNova\TradeSentry
   venv\Scripts\activate  # Windows
   # source venv/bin/activate  # Linux/macOS
   ```

2. **Run the project:**
   ```bash
   python tradesentry.py
   # or
   python MarketScanner.py --monitor XAUUSD 5
   ```

3. **Stop working:**
   ```bash
   deactivate
   ```

This setup ensures a clean, reproducible environment for the TradeSentry trading system.