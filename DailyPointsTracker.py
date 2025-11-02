# -*- coding: utf-8 -*-
"""
DailyPointsTracker.py - 今日点数变化追踪器
Standalone script to calculate how many points a symbol has moved from today's open
实时显示从今日开盘到现在的点数变化
"""

import MetaTrader5 as mt5
from datetime import datetime, time, timedelta
import time as time_module
import sys
from typing import Dict, Tuple, Optional

# ==================== 颜色定义 ====================

class Colors:
    """Console color codes"""
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    MAGENTA = '\033[95m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'
    RESET = '\033[0m'
    WHITE = '\033[97m'
    GRAY = '\033[90m'

# ==================== 主类 ====================

class DailyPointsTracker:
    """日内点数变化追踪器"""

    def __init__(self, symbol: str = "XAUUSD+"):
        """
        初始化追踪器

        Args:
            symbol: 交易品种
        """
        self.symbol = symbol
        self.symbol_info = None
        self.is_initialized = False

        # 初始化MT5
        self._init_mt5()

    def _init_mt5(self):
        """初始化MT5连接"""
        if not mt5.initialize():
            raise Exception("❌ MT5初始化失败！请确保MT5已打开并允许自动交易。")

        # 确保品种可用
        if not mt5.symbol_select(self.symbol, True):
            raise Exception(f"❌ 无法选择品种: {self.symbol}")

        self.symbol_info = mt5.symbol_info(self.symbol)
        if self.symbol_info is None:
            raise Exception(f"❌ 无法获取品种信息: {self.symbol}")

        self.is_initialized = True
        print(f"{Colors.GREEN}✓ MT5连接成功{Colors.RESET}")
        print(f"{Colors.CYAN}品种: {self.symbol}{Colors.RESET}")
        print(f"{Colors.GRAY}点值: {self.symbol_info.point}{Colors.RESET}\n")

    def _get_today_open(self) -> Tuple[Optional[float], Optional[datetime]]:
        """
        获取今日开盘价

        Returns:
            (开盘价, 开盘时间) 或 (None, None)
        """
        # 获取当前服务器时间
        server_time = datetime.fromtimestamp(mt5.symbol_info_tick(self.symbol).time)

        # 获取今天的日期（服务器时区）
        today = server_time.date()

        # 尝试从D1时间框架获取今日数据
        rates_d1 = mt5.copy_rates_from_pos(self.symbol, mt5.TIMEFRAME_D1, 0, 2)

        if rates_d1 is not None and len(rates_d1) > 0:
            # 获取最新日K线
            latest_day = rates_d1[-1]
            day_time = datetime.fromtimestamp(latest_day['time'])

            # 检查是否是今天
            if day_time.date() == today:
                return float(latest_day['open']), day_time

            # 如果最新日K不是今天，说明今天刚开始，使用当前价格
            current_tick = mt5.symbol_info_tick(self.symbol)
            if current_tick:
                return float(current_tick.bid), server_time

        # 备用方法：从H1获取今日开盘
        # 获取今日0点的时间戳
        today_start = datetime.combine(today, time.min)

        # 获取从今日0点开始的K线
        rates_h1 = mt5.copy_rates_from(self.symbol, mt5.TIMEFRAME_H1, today_start, 24)

        if rates_h1 is not None and len(rates_h1) > 0:
            first_candle = rates_h1[0]
            return float(first_candle['open']), datetime.fromtimestamp(first_candle['time'])

        return None, None

    def _get_current_price(self) -> Tuple[Optional[float], Optional[float], Optional[datetime]]:
        """
        获取当前价格

        Returns:
            (买价, 卖价, 时间) 或 (None, None, None)
        """
        tick = mt5.symbol_info_tick(self.symbol)
        if tick is None:
            return None, None, None

        return float(tick.bid), float(tick.ask), datetime.fromtimestamp(tick.time)

    def _calculate_points(self, price1: float, price2: float) -> float:
        """
        计算两个价格之间的点数差异

        Args:
            price1: 起始价格
            price2: 结束价格

        Returns:
            点数（正数=上涨，负数=下跌）
        """
        price_diff = price2 - price1
        points = price_diff / self.symbol_info.point
        return points

    def get_daily_movement(self) -> Dict:
        """
        获取今日点数变化

        Returns:
            包含详细信息的字典
        """
        # 获取今日开盘价
        open_price, open_time = self._get_today_open()
        if open_price is None:
            return {'error': '无法获取今日开盘价'}

        # 获取当前价格
        bid_price, ask_price, current_time = self._get_current_price()
        if bid_price is None:
            return {'error': '无法获取当前价格'}

        # 使用中间价计算
        current_price = (bid_price + ask_price) / 2

        # 计算点数变化
        points_moved = self._calculate_points(open_price, current_price)
        points_high = 0
        points_low = 0

        # 获取今日最高最低价（从M1获取以提高精度）
        today_start = datetime.combine(current_time.date(), time.min)
        rates_m1 = mt5.copy_rates_from(self.symbol, mt5.TIMEFRAME_M1, today_start, 1440)  # 一天最多1440分钟

        if rates_m1 is not None and len(rates_m1) > 0:
            high_price = max([r['high'] for r in rates_m1])
            low_price = min([r['low'] for r in rates_m1])

            points_high = self._calculate_points(open_price, high_price)
            points_low = self._calculate_points(open_price, low_price)
        else:
            # 备用：使用当前价格
            points_high = max(0, points_moved)
            points_low = min(0, points_moved)

        # 计算今日已走范围
        total_range = abs(points_high) + abs(points_low)

        # 计算百分比变化
        pct_change = (current_price - open_price) / open_price * 100 if open_price != 0 else 0

        return {
            'symbol': self.symbol,
            'open_price': round(open_price, self.symbol_info.digits),
            'current_price': round(current_price, self.symbol_info.digits),
            'bid_price': round(bid_price, self.symbol_info.digits),
            'ask_price': round(ask_price, self.symbol_info.digits),
            'high_price': round(high_price, self.symbol_info.digits) if rates_m1 is not None else None,
            'low_price': round(low_price, self.symbol_info.digits) if rates_m1 is not None else None,
            'points_moved': round(points_moved, 1),
            'points_high': round(points_high, 1),
            'points_low': round(points_low, 1),
            'total_range': round(total_range, 1),
            'pct_change': round(pct_change, 3),
            'open_time': open_time,
            'current_time': current_time,
            'direction': 'UP' if points_moved > 0 else ('DOWN' if points_moved < 0 else 'FLAT')
        }

    def print_simple(self, data: Dict):
        """简单输出格式"""
        if 'error' in data:
            print(f"{Colors.RED}错误: {data['error']}{Colors.RESET}")
            return

        direction_color = Colors.GREEN if data['direction'] == 'UP' else (Colors.RED if data['direction'] == 'DOWN' else Colors.YELLOW)
        direction_icon = "↑" if data['direction'] == 'UP' else ("↓" if data['direction'] == 'DOWN' else "→")

        print(f"{Colors.BOLD}{data['symbol']}{Colors.RESET}: {direction_color}{direction_icon} {data['points_moved']:+.1f} points{Colors.RESET} ({data['pct_change']:+.3f}%)")
        print(f"开盘: {data['open_price']} → 当前: {data['current_price']}")

    def print_detailed(self, data: Dict):
        """详细输出格式"""
        if 'error' in data:
            print(f"{Colors.RED}错误: {data['error']}{Colors.RESET}")
            return

        direction_color = Colors.GREEN if data['direction'] == 'UP' else (Colors.RED if data['direction'] == 'DOWN' else Colors.YELLOW)
        direction_icon = "↑" if data['direction'] == 'UP' else ("↓" if data['direction'] == 'DOWN' else "→")

        # 标题
        print(f"\n{Colors.BOLD}{Colors.CYAN}{'=' * 80}{Colors.RESET}")
        print(f"{Colors.BOLD}{Colors.WHITE}  今日点数变化追踪 - {data['symbol']}{Colors.RESET}")
        print(f"{Colors.CYAN}{'=' * 80}{Colors.RESET}\n")

        # 时间信息
        print(f"{Colors.BOLD}交易日期:{Colors.RESET} {data['current_time'].strftime('%Y-%m-%d')}")
        print(f"{Colors.BOLD}开盘时间:{Colors.RESET} {data['open_time'].strftime('%H:%M:%S')}")
        print(f"{Colors.BOLD}当前时间:{Colors.RESET} {data['current_time'].strftime('%H:%M:%S')}")

        # 计算已交易时长
        time_elapsed = data['current_time'] - data['open_time']
        hours = time_elapsed.seconds // 3600
        minutes = (time_elapsed.seconds % 3600) // 60
        print(f"{Colors.BOLD}已交易:{Colors.RESET} {hours}小时{minutes}分钟\n")

        # 价格信息
        print(f"{Colors.BOLD}价格变化:{Colors.RESET}")
        print(f"  开盘价:  {Colors.CYAN}{data['open_price']}{Colors.RESET}")
        print(f"  当前价:  {Colors.WHITE}{data['current_price']}{Colors.RESET}")
        print(f"  买价:    {Colors.GREEN}{data['bid_price']}{Colors.RESET}")
        print(f"  卖价:    {Colors.RED}{data['ask_price']}{Colors.RESET}")

        if data['high_price'] and data['low_price']:
            print(f"  最高价:  {Colors.GREEN}{data['high_price']}{Colors.RESET}")
            print(f"  最低价:  {Colors.RED}{data['low_price']}{Colors.RESET}")
        print()

        # 点数变化（主要信息）
        print(f"{Colors.BOLD}{Colors.UNDERLINE}点数统计:{Colors.RESET}")

        # 当前点数变化
        points_bar = self._create_bar(data['points_moved'], -data['total_range']/2 if data['total_range'] > 0 else -100, data['total_range']/2 if data['total_range'] > 0 else 100)
        print(f"  当前变化: {direction_color}{Colors.BOLD}{data['points_moved']:+.1f} 点{Colors.RESET} {direction_icon}")
        print(f"           {direction_color}{points_bar}{Colors.RESET}")

        # 最高点数
        if data['points_high'] > 0:
            print(f"  最高涨至: {Colors.GREEN}+{data['points_high']:.1f} 点{Colors.RESET} ↑")

        # 最低点数
        if data['points_low'] < 0:
            print(f"  最低跌至: {Colors.RED}{data['points_low']:.1f} 点{Colors.RESET} ↓")

        # 今日震荡幅度
        print(f"  震荡幅度: {Colors.YELLOW}{data['total_range']:.1f} 点{Colors.RESET}")
        print()

        # 百分比变化
        pct_color = Colors.GREEN if data['pct_change'] > 0 else (Colors.RED if data['pct_change'] < 0 else Colors.YELLOW)
        print(f"{Colors.BOLD}百分比变化:{Colors.RESET} {pct_color}{data['pct_change']:+.3f}%{Colors.RESET}\n")

        # 趋势分析
        print(f"{Colors.BOLD}趋势分析:{Colors.RESET}")

        if abs(data['points_moved']) < 50:
            trend_text = "震荡盘整"
            trend_color = Colors.YELLOW
        elif data['direction'] == 'UP':
            if data['points_moved'] > 150:
                trend_text = "强势上涨"
                trend_color = Colors.GREEN
            else:
                trend_text = "温和上涨"
                trend_color = Colors.GREEN
        else:
            if data['points_moved'] < -150:
                trend_text = "强势下跌"
                trend_color = Colors.RED
            else:
                trend_text = "温和下跌"
                trend_color = Colors.RED

        print(f"  {trend_color}{Colors.BOLD}{trend_text}{Colors.RESET}")

        # 当前位置
        if data['total_range'] > 0:
            position_pct = ((data['points_moved'] - data['points_low']) / data['total_range']) * 100
            print(f"  当前位于今日范围的 {Colors.CYAN}{position_pct:.0f}%{Colors.RESET} 位置")

            if position_pct > 80:
                print(f"  {Colors.YELLOW}⚠ 接近今日高点，注意回调风险{Colors.RESET}")
            elif position_pct < 20:
                print(f"  {Colors.YELLOW}⚠ 接近今日低点，注意反弹可能{Colors.RESET}")

        # 底部
        print(f"\n{Colors.CYAN}{'=' * 80}{Colors.RESET}\n")

    def _create_bar(self, value: float, min_val: float, max_val: float, width: int = 40) -> str:
        """
        创建可视化进度条

        Args:
            value: 当前值
            min_val: 最小值
            max_val: 最大值
            width: 条形宽度

        Returns:
            进度条字符串
        """
        if max_val == min_val:
            normalized = 0.5
        else:
            normalized = (value - min_val) / (max_val - min_val)

        normalized = max(0, min(1, normalized))

        filled = int(normalized * width)
        bar = "█" * filled + "░" * (width - filled)

        return f"[{bar}]"

    def monitor_live(self, interval: int = 5, mode: str = "detailed"):
        """
        实时监控模式

        Args:
            interval: 刷新间隔（秒）
            mode: 显示模式 (simple/detailed)
        """
        print(f"{Colors.BOLD}{Colors.CYAN}启动实时监控: {self.symbol}{Colors.RESET}")
        print(f"刷新间隔: {interval}秒 | 显示模式: {mode}")
        print(f"{Colors.CYAN}{'-' * 80}{Colors.RESET}\n")

        try:
            count = 0
            while True:
                count += 1
                data = self.get_daily_movement()

                if mode == "detailed":
                    # 清屏（可选）
                    # print("\033[H\033[J")
                    self.print_detailed(data)
                else:
                    print(f"\n{Colors.GRAY}[更新 #{count}]{Colors.RESET}")
                    self.print_simple(data)

                print(f"{Colors.GRAY}下次更新: {interval}秒后... (Ctrl+C 停止){Colors.RESET}")
                time_module.sleep(interval)

        except KeyboardInterrupt:
            print(f"\n{Colors.YELLOW}停止监控{Colors.RESET}")

    def close(self):
        """关闭MT5连接"""
        if self.is_initialized:
            mt5.shutdown()
            self.is_initialized = False
            print(f"{Colors.GRAY}MT5连接已关闭{Colors.RESET}")

# ==================== 命令行接口 ====================

def main():
    """主函数"""

    # 默认参数
    symbol = "XAUUSD"
    mode = "detailed"
    monitor = False
    interval = 5

    # 解析命令行参数
    if len(sys.argv) > 1:
        # 检查是否是监控模式
        if "--monitor" in sys.argv or "-m" in sys.argv:
            monitor = True
            monitor_idx = sys.argv.index("--monitor") if "--monitor" in sys.argv else sys.argv.index("-m")

            # 获取品种
            if monitor_idx + 1 < len(sys.argv):
                symbol = sys.argv[monitor_idx + 1]

            # 获取间隔
            if monitor_idx + 2 < len(sys.argv) and sys.argv[monitor_idx + 2].isdigit():
                interval = int(sys.argv[monitor_idx + 2])

            # 获取模式
            if monitor_idx + 3 < len(sys.argv):
                mode = sys.argv[monitor_idx + 3]

        elif "--help" in sys.argv or "-h" in sys.argv:
            # 显示帮助
            print(f"\n{Colors.BOLD}{Colors.CYAN}今日点数变化追踪器 - 使用方法{Colors.RESET}\n")
            print(f"{Colors.GREEN}单次查询:{Colors.RESET}")
            print(f"  python DailyPointsTracker.py XAUUSD simple")
            print(f"  python DailyPointsTracker.py XAUUSD detailed")
            print(f"  python DailyPointsTracker.py EURUSD\n")
            print(f"{Colors.CYAN}实时监控:{Colors.RESET}")
            print(f"  python DailyPointsTracker.py --monitor XAUUSD 5 detailed")
            print(f"  python DailyPointsTracker.py -m XAUUSD 10 simple\n")
            print(f"{Colors.YELLOW}参数说明:{Colors.RESET}")
            print(f"  SYMBOL:   交易品种 (默认: XAUUSD)")
            print(f"  INTERVAL: 刷新间隔秒数 (默认: 5)")
            print(f"  MODE:     显示模式 simple/detailed (默认: detailed)\n")
            return

        else:
            # 单次查询模式
            symbol = sys.argv[1]
            if len(sys.argv) > 2:
                mode = sys.argv[2]

    # 创建追踪器
    tracker = None
    try:
        tracker = DailyPointsTracker(symbol)

        if monitor:
            # 监控模式
            tracker.monitor_live(interval, mode)
        else:
            # 单次查询
            data = tracker.get_daily_movement()

            if mode == "simple":
                tracker.print_simple(data)
            else:
                tracker.print_detailed(data)

    except Exception as e:
        print(f"{Colors.RED}错误: {e}{Colors.RESET}")
        import traceback
        traceback.print_exc()

    finally:
        if tracker:
            tracker.close()

if __name__ == "__main__":
    main()
