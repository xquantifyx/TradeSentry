# -*- coding: utf-8 -*-
"""
Test script for enhanced MarketScanner
Tests the new win probability and professional output features
"""

import sys
import os

# Add the current directory to the path
sys.path.insert(0, os.path.dirname(__file__))

from MarketScanner import analyze_market, MarketScanner

def test_json_output():
    """Test JSON output format"""
    print("\n" + "="*80)
    print("TEST 1: JSON Output Format")
    print("="*80)
    result = analyze_market("XAUUSD", "json")
    print(result[:500])  # Print first 500 chars
    print("...")
    print("\n✓ JSON output test complete\n")

def test_simple_output():
    """Test simple signal output"""
    print("\n" + "="*80)
    print("TEST 2: Simple Signal Output")
    print("="*80)
    signal = analyze_market("XAUUSD", "simple")
    print(f"Signal: {signal}")
    print("\n✓ Simple output test complete\n")

def test_professional_output():
    """Test professional output format"""
    print("\n" + "="*80)
    print("TEST 3: Professional Output Format (Main Feature)")
    print("="*80)
    analyze_market("XAUUSD", "professional")
    print("\n✓ Professional output test complete\n")

def test_win_probability_calculation():
    """Test win probability calculation"""
    print("\n" + "="*80)
    print("TEST 4: Win Probability Calculation")
    print("="*80)

    scanner = MarketScanner("XAUUSD")
    result = scanner.scan()
    scanner.close()

    if 'error' not in result:
        signal = result['signal']
        print(f"Signal Direction: {signal['direction']}")
        print(f"Win Probability: {signal['win_probability']}%")
        print(f"Win Factors: {len(signal['win_factors'])} factors")
        print(f"Risk/Reward Ratio: {signal['risk_reward_ratio']}:1")
        print("\nWin Probability Breakdown:")
        for factor in signal['win_factors']:
            print(f"  - {factor}")
        print("\n✓ Win probability calculation test complete\n")
    else:
        print(f"Error: {result['error']}")

if __name__ == "__main__":
    print("\n" + "█"*80)
    print("█" + " "*78 + "█")
    print("█" + "  TRADESENTRY MARKETSCANNER - ENHANCED FEATURES TEST SUITE".center(78) + "█")
    print("█" + " "*78 + "█")
    print("█"*80)

    try:
        # Run all tests
        test_json_output()
        test_simple_output()
        test_win_probability_calculation()
        test_professional_output()  # Run this last as it's the most visual

        print("\n" + "█"*80)
        print("█" + " "*78 + "█")
        print("█" + "  ALL TESTS COMPLETED SUCCESSFULLY".center(78) + "█")
        print("█" + " "*78 + "█")
        print("█"*80 + "\n")

    except Exception as e:
        print(f"\n❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
