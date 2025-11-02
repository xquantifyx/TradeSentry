# -*- coding: utf-8 -*-
"""
Quick test for DailyPointsTracker
"""

from DailyPointsTracker import DailyPointsTracker

def test_basic_functionality():
    """Test basic tracking functionality"""
    print("="*80)
    print("Testing DailyPointsTracker...")
    print("="*80)

    tracker = None
    try:
        # Test 1: Initialize
        print("\n[TEST 1] Initializing tracker...")
        tracker = DailyPointsTracker("XAUUSD")
        print("✓ Initialization successful")

        # Test 2: Get daily movement
        print("\n[TEST 2] Getting daily movement data...")
        data = tracker.get_daily_movement()

        if 'error' in data:
            print(f"✗ Error: {data['error']}")
            return

        print("✓ Data retrieved successfully")
        print(f"  - Open price: {data['open_price']}")
        print(f"  - Current price: {data['current_price']}")
        print(f"  - Points moved: {data['points_moved']}")
        print(f"  - Direction: {data['direction']}")

        # Test 3: Simple output
        print("\n[TEST 3] Testing simple output format...")
        tracker.print_simple(data)
        print("✓ Simple output OK")

        # Test 4: Detailed output
        print("\n[TEST 4] Testing detailed output format...")
        tracker.print_detailed(data)
        print("✓ Detailed output OK")

        print("\n" + "="*80)
        print("ALL TESTS PASSED ✓")
        print("="*80)

    except Exception as e:
        print(f"\n✗ Test failed: {e}")
        import traceback
        traceback.print_exc()

    finally:
        if tracker:
            tracker.close()

if __name__ == "__main__":
    test_basic_functionality()
