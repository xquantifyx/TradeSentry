# -*- coding: utf-8 -*-
"""
TradingAnalyzer.py - 专业交易历史分析工具 (World-Class Trading Analytics)

功能：
- 多维度交易分析（时段、星期、月份、品种）
- 专业交易统计指标（胜率、盈亏比、夏普比率、最大回撤等）
- 交易时段分析（亚洲、欧洲、美国、悉尼市场）
- 可视化HTML报告生成
- 交易行为模式识别

Author: TradeSentry Team
Version: 1.0.0
"""

import MetaTrader5 as mt5
import pandas as pd
import numpy as np
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Tuple, Optional
import json
import os
from collections import defaultdict
import warnings
warnings.filterwarnings('ignore')

# ===== 配置部分 =====
ANALYSIS_CONFIG = {
    "MT5_LOGIN": 1931847,
    "MT5_PASSWORD": "Goodluck@113141",
    "MT5_SERVER": "Bybit-Live",
    "ANALYSIS_DAYS": 90,  # 分析最近多少天的交易
    "TIMEZONE_OFFSET": 0,  # GMT偏移，0表示GMT时间
    "MIN_TRADES_FOR_PATTERN": 5,  # 识别模式所需的最小交易数
    "OUTPUT_HTML": True,  # 是否生成HTML报告
    "OUTPUT_PDF": True,   # 是否生成PDF报告（需要安装 weasyprint 或 pdfkit）
    "OUTPUT_FILE": "xquantify_trading_analysis_report.html"
}

# ===== 交易时段定义（GMT时间）=====
TRADING_SESSIONS = {
    "Sydney": {"start": 21, "end": 6, "name": "悉尼时段"},
    "Tokyo": {"start": 0, "end": 9, "name": "东京时段/亚洲时段"},
    "London": {"start": 7, "end": 16, "name": "伦敦时段/欧洲时段"},
    "NewYork": {"start": 12, "end": 21, "name": "纽约时段/美国时段"}
}

# 市场重叠时段
OVERLAP_SESSIONS = {
    "London-NewYork": {"start": 12, "end": 16, "name": "欧美重叠"},
    "Tokyo-London": {"start": 7, "end": 9, "name": "亚欧重叠"}
}

# ===== 核心分析类 =====
class TradingAnalyzer:
    """专业交易分析器"""

    def __init__(self, config: Dict = None):
        self.config = config or ANALYSIS_CONFIG
        self.trades_df = None
        self.analysis_results = {}

    def log(self, msg: str):
        """日志输出"""
        print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}")

    def connect_mt5(self) -> bool:
        """连接MT5"""
        try:
            if not mt5.initialize():
                self.log(f"❌ MT5初始化失败: {mt5.last_error()}")
                return False

            if not mt5.login(
                login=self.config['MT5_LOGIN'],
                password=self.config['MT5_PASSWORD'],
                server=self.config['MT5_SERVER']
            ):
                self.log(f"❌ 登录失败: {mt5.last_error()}")
                return False

            account = mt5.account_info()
            self.log(f"✓ 已连接MT5 · 账户={account.login} · 服务器={self.config['MT5_SERVER']}")
            return True

        except Exception as e:
            self.log(f"❌ 连接异常: {e}")
            return False

    def fetch_trade_history(self) -> pd.DataFrame:
        """获取交易历史"""
        try:
            # 计算时间范围
            end_date = datetime.now(timezone.utc)
            start_date = end_date - timedelta(days=self.config['ANALYSIS_DAYS'])

            self.log(f"📊 提取交易历史: {start_date.date()} 至 {end_date.date()}")

            # 获取历史交易
            deals = mt5.history_deals_get(start_date, end_date)

            if deals is None or len(deals) == 0:
                self.log("⚠️ 未找到交易记录")
                return pd.DataFrame()

            # 转换为DataFrame
            df = pd.DataFrame(list(deals), columns=deals[0]._asdict().keys())

            # 过滤：仅保留平仓交易（有盈亏的）
            df = df[df['entry'] == 1]  # 1 = OUT (平仓)

            # 时间转换
            df['time'] = pd.to_datetime(df['time'], unit='s')
            df['time_gmt'] = df['time']  # GMT时间 (服务器时间)
            df['time_beijing'] = df['time'] + timedelta(hours=8)  # 北京时间 (GMT+8)

            self.log(f"✓ 成功提取 {len(df)} 笔交易记录")

            return df

        except Exception as e:
            self.log(f"❌ 提取交易历史失败: {e}")
            return pd.DataFrame()

    def identify_trading_session(self, hour: int) -> List[str]:
        """识别交易时段（一笔交易可能属于多个时段）"""
        sessions = []

        for session_id, session_info in TRADING_SESSIONS.items():
            start = session_info['start']
            end = session_info['end']

            # 处理跨日情况（如悉尼时段 21:00-06:00）
            if start > end:
                if hour >= start or hour < end:
                    sessions.append(session_id)
            else:
                if start <= hour < end:
                    sessions.append(session_id)

        # 检查重叠时段
        for overlap_id, overlap_info in OVERLAP_SESSIONS.items():
            start = overlap_info['start']
            end = overlap_info['end']
            if start <= hour < end:
                sessions.append(overlap_id)

        return sessions if sessions else ['Unknown']

    def enrich_trades_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """丰富交易数据（添加时段、星期等维度）"""
        try:
            if df.empty:
                return df

            # 添加时段信息
            df['hour_gmt'] = df['time_gmt'].dt.hour
            df['trading_sessions'] = df['hour_gmt'].apply(self.identify_trading_session)

            # 展开时段（一笔交易可能属于多个时段）
            df_expanded = df.explode('trading_sessions')
            df_expanded['session'] = df_expanded['trading_sessions']

            # 添加时间维度
            df_expanded['weekday'] = df_expanded['time_gmt'].dt.dayofweek  # 0=Monday
            df_expanded['weekday_name'] = df_expanded['time_gmt'].dt.strftime('%A')
            df_expanded['month'] = df_expanded['time_gmt'].dt.month
            df_expanded['month_name'] = df_expanded['time_gmt'].dt.strftime('%B')
            df_expanded['date'] = df_expanded['time_gmt'].dt.date

            # 添加盈亏分类
            df_expanded['is_profit'] = df_expanded['profit'] > 0
            df_expanded['trade_result'] = df_expanded['profit'].apply(
                lambda x: 'Win' if x > 0 else ('Loss' if x < 0 else 'Breakeven')
            )

            self.log(f"✓ 数据丰富化完成")
            return df_expanded

        except Exception as e:
            self.log(f"❌ 数据丰富化失败: {e}")
            return df

    def analyze_by_session(self, df: pd.DataFrame) -> Dict:
        """按交易时段分析"""
        try:
            results = {}

            for session in df['session'].unique():
                session_df = df[df['session'] == session]

                total_trades = len(session_df)
                winning_trades = len(session_df[session_df['profit'] > 0])
                losing_trades = len(session_df[session_df['profit'] < 0])

                total_profit = session_df['profit'].sum()
                avg_profit = session_df['profit'].mean()

                win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0

                # 盈亏比
                avg_win = session_df[session_df['profit'] > 0]['profit'].mean() if winning_trades > 0 else 0
                avg_loss = abs(session_df[session_df['profit'] < 0]['profit'].mean()) if losing_trades > 0 else 0
                profit_factor = (avg_win / avg_loss) if avg_loss > 0 else 0

                # 获取时段名称
                session_name = session
                for sid, sinfo in {**TRADING_SESSIONS, **OVERLAP_SESSIONS}.items():
                    if sid == session:
                        session_name = sinfo['name']
                        break

                results[session] = {
                    'name': session_name,
                    'total_trades': total_trades,
                    'winning_trades': winning_trades,
                    'losing_trades': losing_trades,
                    'win_rate': win_rate,
                    'total_profit': total_profit,
                    'avg_profit': avg_profit,
                    'avg_win': avg_win,
                    'avg_loss': avg_loss,
                    'profit_factor': profit_factor
                }

            # 按总盈利排序
            results = dict(sorted(results.items(), key=lambda x: x[1]['total_profit'], reverse=True))

            self.log(f"✓ 时段分析完成: {len(results)} 个时段")
            return results

        except Exception as e:
            self.log(f"❌ 时段分析失败: {e}")
            return {}

    def analyze_by_weekday(self, df: pd.DataFrame) -> Dict:
        """按星期分析"""
        try:
            results = {}
            weekday_names = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
            weekday_names_cn = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']

            for weekday in range(7):
                weekday_df = df[df['weekday'] == weekday]

                if len(weekday_df) == 0:
                    continue

                total_trades = len(weekday_df)
                winning_trades = len(weekday_df[weekday_df['profit'] > 0])
                losing_trades = len(weekday_df[weekday_df['profit'] < 0])

                total_profit = weekday_df['profit'].sum()
                avg_profit = weekday_df['profit'].mean()
                win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0

                results[weekday] = {
                    'name_en': weekday_names[weekday],
                    'name_cn': weekday_names_cn[weekday],
                    'total_trades': total_trades,
                    'winning_trades': winning_trades,
                    'losing_trades': losing_trades,
                    'win_rate': win_rate,
                    'total_profit': total_profit,
                    'avg_profit': avg_profit
                }

            self.log(f"✓ 星期分析完成")
            return results

        except Exception as e:
            self.log(f"❌ 星期分析失败: {e}")
            return {}

    def analyze_by_symbol(self, df: pd.DataFrame) -> Dict:
        """按交易品种分析"""
        try:
            results = {}

            for symbol in df['symbol'].unique():
                symbol_df = df[df['symbol'] == symbol]

                total_trades = len(symbol_df)
                winning_trades = len(symbol_df[symbol_df['profit'] > 0])
                losing_trades = len(symbol_df[symbol_df['profit'] < 0])

                total_profit = symbol_df['profit'].sum()
                avg_profit = symbol_df['profit'].mean()
                win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0

                results[symbol] = {
                    'total_trades': total_trades,
                    'winning_trades': winning_trades,
                    'losing_trades': losing_trades,
                    'win_rate': win_rate,
                    'total_profit': total_profit,
                    'avg_profit': avg_profit
                }

            # 按交易次数排序
            results = dict(sorted(results.items(), key=lambda x: x[1]['total_trades'], reverse=True))

            self.log(f"✓ 品种分析完成: {len(results)} 个品种")
            return results

        except Exception as e:
            self.log(f"❌ 品种分析失败: {e}")
            return {}

    def analyze_by_hour(self, df: pd.DataFrame) -> Dict:
        """按小时分析（24小时精细分析）"""
        try:
            results = {}

            for hour in range(24):
                hour_df = df[df['hour_gmt'] == hour]

                if len(hour_df) == 0:
                    results[hour] = {
                        'hour': hour,
                        'total_trades': 0,
                        'winning_trades': 0,
                        'losing_trades': 0,
                        'win_rate': 0,
                        'total_profit': 0,
                        'avg_profit': 0,
                        'total_volume': 0,
                        'avg_volume': 0
                    }
                    continue

                total_trades = len(hour_df)
                winning_trades = len(hour_df[hour_df['profit'] > 0])
                losing_trades = len(hour_df[hour_df['profit'] < 0])

                total_profit = hour_df['profit'].sum()
                avg_profit = hour_df['profit'].mean()
                win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0

                # 计算总手数和平均手数
                total_volume = hour_df['volume'].sum()
                avg_volume = hour_df['volume'].mean()

                results[hour] = {
                    'hour': hour,
                    'total_trades': total_trades,
                    'winning_trades': winning_trades,
                    'losing_trades': losing_trades,
                    'win_rate': win_rate,
                    'total_profit': total_profit,
                    'avg_profit': avg_profit,
                    'total_volume': total_volume,
                    'avg_volume': avg_volume
                }

            self.log(f"✓ 小时分析完成: 24小时详细数据")
            return results

        except Exception as e:
            self.log(f"❌ 小时分析失败: {e}")
            return {}

    def analyze_by_15min(self, df: pd.DataFrame) -> Dict:
        """按15分钟级别分析（超精细分析）"""
        try:
            results = {}

            # 添加15分钟时段字段
            df_copy = df.copy()
            df_copy['minute'] = df_copy['time_gmt'].dt.minute
            df_copy['quarter'] = df_copy['minute'] // 15  # 0, 1, 2, 3 代表 0-14, 15-29, 30-44, 45-59

            # 24小时 x 4个15分钟 = 96个时段
            for hour in range(24):
                for quarter in range(4):
                    quarter_df = df_copy[(df_copy['hour_gmt'] == hour) & (df_copy['quarter'] == quarter)]

                    minute_start = quarter * 15
                    minute_end = minute_start + 14
                    time_label = f"{hour:02d}:{minute_start:02d}-{hour:02d}:{minute_end:02d}"

                    if len(quarter_df) == 0:
                        results[time_label] = {
                            'hour': hour,
                            'quarter': quarter,
                            'time_label': time_label,
                            'total_trades': 0,
                            'winning_trades': 0,
                            'total_profit': 0,
                            'win_rate': 0,
                            'total_volume': 0
                        }
                        continue

                    total_trades = len(quarter_df)
                    winning_trades = len(quarter_df[quarter_df['profit'] > 0])
                    total_profit = quarter_df['profit'].sum()
                    win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0
                    total_volume = quarter_df['volume'].sum()

                    results[time_label] = {
                        'hour': hour,
                        'quarter': quarter,
                        'time_label': time_label,
                        'total_trades': total_trades,
                        'winning_trades': winning_trades,
                        'total_profit': total_profit,
                        'win_rate': win_rate,
                        'total_volume': total_volume
                    }

            self.log(f"✓ 15分钟分析完成: 96个时段详细数据")
            return results

        except Exception as e:
            self.log(f"❌ 15分钟分析失败: {e}")
            return {}

    def analyze_hourly_heatmap_data(self, df: pd.DataFrame) -> Dict:
        """生成小时热力图数据（星期 x 小时）"""
        try:
            # 创建 7天 x 24小时 矩阵
            heatmap_data = {
                'trades': [[0 for _ in range(24)] for _ in range(7)],
                'profit': [[0 for _ in range(24)] for _ in range(7)],
                'volume': [[0 for _ in range(24)] for _ in range(7)],
                'winrate': [[0 for _ in range(24)] for _ in range(7)]
            }

            for weekday in range(7):
                for hour in range(24):
                    hour_day_df = df[(df['weekday'] == weekday) & (df['hour_gmt'] == hour)]

                    if len(hour_day_df) > 0:
                        heatmap_data['trades'][weekday][hour] = len(hour_day_df)
                        heatmap_data['profit'][weekday][hour] = round(hour_day_df['profit'].sum(), 2)
                        heatmap_data['volume'][weekday][hour] = round(hour_day_df['volume'].sum(), 2)

                        winning = len(hour_day_df[hour_day_df['profit'] > 0])
                        heatmap_data['winrate'][weekday][hour] = round((winning / len(hour_day_df) * 100), 1) if len(hour_day_df) > 0 else 0

            self.log(f"✓ 热力图数据生成完成: 7天 x 24小时")
            return heatmap_data

        except Exception as e:
            self.log(f"❌ 热力图数据生成失败: {e}")
            return {}

    def calculate_advanced_metrics(self, df: pd.DataFrame) -> Dict:
        """计算高级交易指标"""
        try:
            metrics = {}

            # 基础统计
            metrics['total_trades'] = len(df)
            metrics['winning_trades'] = len(df[df['profit'] > 0])
            metrics['losing_trades'] = len(df[df['profit'] < 0])
            metrics['breakeven_trades'] = len(df[df['profit'] == 0])

            # 胜率
            metrics['win_rate'] = (metrics['winning_trades'] / metrics['total_trades'] * 100) if metrics['total_trades'] > 0 else 0

            # 盈利统计
            metrics['total_profit'] = df['profit'].sum()
            metrics['total_win'] = df[df['profit'] > 0]['profit'].sum()
            metrics['total_loss'] = abs(df[df['profit'] < 0]['profit'].sum())

            metrics['avg_profit'] = df['profit'].mean()
            metrics['avg_win'] = df[df['profit'] > 0]['profit'].mean() if metrics['winning_trades'] > 0 else 0
            metrics['avg_loss'] = abs(df[df['profit'] < 0]['profit'].mean()) if metrics['losing_trades'] > 0 else 0

            # 盈亏比（Profit Factor）
            metrics['profit_factor'] = (metrics['total_win'] / metrics['total_loss']) if metrics['total_loss'] > 0 else 0

            # 风险回报比（Risk/Reward Ratio）
            metrics['risk_reward_ratio'] = (metrics['avg_win'] / metrics['avg_loss']) if metrics['avg_loss'] > 0 else 0

            # 最大单笔盈利/亏损
            metrics['max_win'] = df['profit'].max()
            metrics['max_loss'] = df['profit'].min()

            # 连续盈利/亏损
            df_sorted = df.sort_values('time')
            consecutive_wins = 0
            consecutive_losses = 0
            max_consecutive_wins = 0
            max_consecutive_losses = 0

            for profit in df_sorted['profit']:
                if profit > 0:
                    consecutive_wins += 1
                    consecutive_losses = 0
                    max_consecutive_wins = max(max_consecutive_wins, consecutive_wins)
                elif profit < 0:
                    consecutive_losses += 1
                    consecutive_wins = 0
                    max_consecutive_losses = max(max_consecutive_losses, consecutive_losses)

            metrics['max_consecutive_wins'] = max_consecutive_wins
            metrics['max_consecutive_losses'] = max_consecutive_losses

            # 最大回撤（基于累计盈利）
            df_sorted['cumulative_profit'] = df_sorted['profit'].cumsum()
            running_max = df_sorted['cumulative_profit'].cummax()
            drawdown = df_sorted['cumulative_profit'] - running_max
            metrics['max_drawdown'] = abs(drawdown.min())

            # 夏普比率（简化版，假设无风险利率为0）
            returns = df_sorted['profit']
            if len(returns) > 1 and returns.std() > 0:
                metrics['sharpe_ratio'] = returns.mean() / returns.std() * np.sqrt(252)  # 年化
            else:
                metrics['sharpe_ratio'] = 0

            # 期望值（每笔交易的期望收益）
            metrics['expectancy'] = (metrics['win_rate'] / 100 * metrics['avg_win']) - ((100 - metrics['win_rate']) / 100 * metrics['avg_loss'])

            self.log(f"✓ 高级指标计算完成")
            return metrics

        except Exception as e:
            self.log(f"❌ 高级指标计算失败: {e}")
            return {}

    def generate_intelligent_recommendations(self, results: Dict) -> Dict:
        """生成智能交易建议"""
        try:
            recommendations = {
                'best_hours': [],
                'avoid_hours': [],
                'best_days': [],
                'avoid_days': [],
                'optimal_sessions': [],
                'risk_warnings': [],
                'strategic_advice': []
            }

            hourly_analysis = results.get('hourly_analysis', {})
            weekday_analysis = results.get('weekday_analysis', {})
            session_analysis = results.get('session_analysis', {})
            metrics = results.get('advanced_metrics', {})

            # 分析最佳交易小时（至少5笔交易，胜率>60%，总盈利>0）
            best_hours = []
            for hour, data in hourly_analysis.items():
                if data['total_trades'] >= 5 and data['win_rate'] >= 60 and data['total_profit'] > 0:
                    best_hours.append({
                        'hour_gmt': hour,
                        'hour_beijing': (hour + 8) % 24,
                        'trades': data['total_trades'],
                        'win_rate': data['win_rate'],
                        'profit': data['total_profit'],
                        'avg_profit': data['avg_profit']
                    })
            # 按盈利排序
            best_hours.sort(key=lambda x: x['profit'], reverse=True)
            recommendations['best_hours'] = best_hours[:5]  # Top 5

            # 分析应避免的交易小时（至少3笔交易，胜率<50%或总亏损）
            avoid_hours = []
            for hour, data in hourly_analysis.items():
                if data['total_trades'] >= 3 and (data['win_rate'] < 50 or data['total_profit'] < -10):
                    avoid_hours.append({
                        'hour_gmt': hour,
                        'hour_beijing': (hour + 8) % 24,
                        'trades': data['total_trades'],
                        'win_rate': data['win_rate'],
                        'loss': data['total_profit']
                    })
            avoid_hours.sort(key=lambda x: x['loss'])
            recommendations['avoid_hours'] = avoid_hours[:5]  # Top 5 worst

            # 分析最佳交易日
            best_days = []
            for day, data in weekday_analysis.items():
                if data['total_trades'] >= 5 and data['total_profit'] > 0:
                    best_days.append({
                        'day': data['name_cn'],
                        'day_en': data['name_en'],
                        'trades': data['total_trades'],
                        'win_rate': data['win_rate'],
                        'profit': data['total_profit']
                    })
            best_days.sort(key=lambda x: x['profit'], reverse=True)
            recommendations['best_days'] = best_days[:3]

            # 分析应避免的交易日
            avoid_days = []
            for day, data in weekday_analysis.items():
                if data['total_trades'] >= 5 and data['total_profit'] < -50:
                    avoid_days.append({
                        'day': data['name_cn'],
                        'day_en': data['name_en'],
                        'trades': data['total_trades'],
                        'win_rate': data['win_rate'],
                        'loss': data['total_profit']
                    })
            avoid_days.sort(key=lambda x: x['loss'])
            recommendations['avoid_days'] = avoid_days[:3]

            # 分析最佳交易时段
            optimal_sessions = []
            for session, data in session_analysis.items():
                if data['total_trades'] >= 10 and data['win_rate'] >= 60 and data['total_profit'] > 0:
                    optimal_sessions.append({
                        'session': data['name'],
                        'trades': data['total_trades'],
                        'win_rate': data['win_rate'],
                        'profit': data['total_profit'],
                        'profit_factor': data['profit_factor']
                    })
            optimal_sessions.sort(key=lambda x: x['profit'], reverse=True)
            recommendations['optimal_sessions'] = optimal_sessions[:3]

            # 风险警告
            if metrics.get('win_rate', 0) < 50:
                recommendations['risk_warnings'].append("⚠️ 整体胜率低于50%，建议重新评估交易策略")

            if metrics.get('profit_factor', 0) < 1:
                recommendations['risk_warnings'].append("⚠️ 盈亏比小于1，亏损大于盈利，需要调整止损策略")

            if metrics.get('max_drawdown', 0) > 1000:
                recommendations['risk_warnings'].append(f"⚠️ 最大回撤{metrics['max_drawdown']:.2f} USD，建议降低仓位或使用更严格的风险管理")

            if metrics.get('max_consecutive_losses', 0) >= 5:
                recommendations['risk_warnings'].append(f"⚠️ 最大连续亏损{metrics['max_consecutive_losses']}笔，建议在连亏3笔后暂停交易")

            # 战略建议
            if metrics.get('expectancy', 0) > 0:
                recommendations['strategic_advice'].append(f"✓ 期望值为正({metrics['expectancy']:.2f} USD/笔)，系统具有长期盈利潜力")
            else:
                recommendations['strategic_advice'].append(f"✗ 期望值为负({metrics['expectancy']:.2f} USD/笔)，需要优化入场和出场策略")

            if metrics.get('sharpe_ratio', 0) > 1:
                recommendations['strategic_advice'].append(f"✓ 夏普比率{metrics['sharpe_ratio']:.2f}，风险调整后收益良好")
            elif metrics.get('sharpe_ratio', 0) < 0:
                recommendations['strategic_advice'].append(f"✗ 夏普比率{metrics['sharpe_ratio']:.2f}，承担的风险未获得相应回报")

            if len(best_hours) > 0:
                top_hour = best_hours[0]
                recommendations['strategic_advice'].append(f"✓ 建议重点关注GMT {top_hour['hour_gmt']:02d}:00时段(北京时间{top_hour['hour_beijing']:02d}:00)，该时段胜率{top_hour['win_rate']:.1f}%")

            if len(best_days) > 0:
                recommendations['strategic_advice'].append(f"✓ {best_days[0]['day']}表现最佳，建议增加该日的交易频率")

            self.log(f"✓ 智能建议生成完成")
            return recommendations

        except Exception as e:
            self.log(f"❌ 智能建议生成失败: {e}")
            return {}

    def run_full_analysis(self) -> Dict:
        """运行完整分析"""
        try:
            self.log("=" * 80)
            self.log("🚀 开始专业交易分析")
            self.log("=" * 80)

            # 连接MT5
            if not self.connect_mt5():
                return {}

            # 获取交易历史
            df = self.fetch_trade_history()
            if df.empty:
                self.log("⚠️ 无交易数据可分析")
                return {}

            # 数据丰富化
            df_enriched = self.enrich_trades_data(df)
            self.trades_df = df_enriched

            # 执行各维度分析
            self.log("\n" + "=" * 80)
            self.log("📈 执行多维度分析")
            self.log("=" * 80)

            results = {
                'session_analysis': self.analyze_by_session(df_enriched),
                'weekday_analysis': self.analyze_by_weekday(df_enriched),
                'symbol_analysis': self.analyze_by_symbol(df_enriched),
                'advanced_metrics': self.calculate_advanced_metrics(df),
                'hourly_analysis': self.analyze_by_hour(df_enriched),
                'quarter_hourly_analysis': self.analyze_by_15min(df_enriched),
                'heatmap_data': self.analyze_hourly_heatmap_data(df_enriched),
                'analysis_period': {
                    'start_date': str(df['time'].min().date()),
                    'end_date': str(df['time'].max().date()),
                    'days': self.config['ANALYSIS_DAYS']
                }
            }

            # 生成智能建议
            results['recommendations'] = self.generate_intelligent_recommendations(results)

            self.analysis_results = results

            # 打印核心结果
            self.print_summary(results)

            # 生成HTML报告
            if self.config.get('OUTPUT_HTML', False):
                self.generate_html_report(results)

            self.log("\n" + "=" * 80)
            self.log("✅ 分析完成！")
            self.log("=" * 80)

            return results

        except Exception as e:
            self.log(f"❌ 完整分析失败: {e}")
            return {}
        finally:
            mt5.shutdown()

    def print_summary(self, results: Dict):
        """打印分析摘要"""
        try:
            metrics = results.get('advanced_metrics', {})
            session_analysis = results.get('session_analysis', {})
            weekday_analysis = results.get('weekday_analysis', {})

            self.log("\n" + "=" * 80)
            self.log("📊 核心交易统计")
            self.log("=" * 80)
            self.log(f"总交易次数: {metrics.get('total_trades', 0)}")
            self.log(f"盈利交易: {metrics.get('winning_trades', 0)} | 亏损交易: {metrics.get('losing_trades', 0)}")
            self.log(f"胜率: {metrics.get('win_rate', 0):.2f}%")
            self.log(f"总盈利: {metrics.get('total_profit', 0):+.2f} USD")
            self.log(f"盈亏比(Profit Factor): {metrics.get('profit_factor', 0):.2f}")
            self.log(f"风险回报比: {metrics.get('risk_reward_ratio', 0):.2f}")
            self.log(f"最大回撤: {metrics.get('max_drawdown', 0):.2f} USD")
            self.log(f"夏普比率: {metrics.get('sharpe_ratio', 0):.2f}")
            self.log(f"期望值: {metrics.get('expectancy', 0):+.2f} USD/交易")

            self.log("\n" + "=" * 80)
            self.log("🌍 最佳交易时段（按盈利排序）")
            self.log("=" * 80)
            for session_id, data in list(session_analysis.items())[:5]:
                self.log(f"{data['name']:20s} | 交易:{data['total_trades']:3d} | 胜率:{data['win_rate']:5.1f}% | 盈利:{data['total_profit']:+8.2f}")

            self.log("\n" + "=" * 80)
            self.log("📅 最佳交易日（按盈利排序）")
            self.log("=" * 80)
            sorted_weekdays = sorted(weekday_analysis.items(), key=lambda x: x[1]['total_profit'], reverse=True)
            for weekday, data in sorted_weekdays[:5]:
                self.log(f"{data['name_cn']:10s} | 交易:{data['total_trades']:3d} | 胜率:{data['win_rate']:5.1f}% | 盈利:{data['total_profit']:+8.2f}")

        except Exception as e:
            self.log(f"❌ 打印摘要失败: {e}")

    def generate_html_report(self, results: Dict):
        """生成HTML可视化报告"""
        try:
            html = self._build_html_report(results)

            output_file = self.config.get('OUTPUT_FILE', 'trading_analysis_report.html')
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write(html)

            abs_path = os.path.abspath(output_file)
            self.log(f"✓ HTML报告已生成: {abs_path}")

            # 生成PDF版本
            if self.config.get('OUTPUT_PDF', True):
                self.generate_pdf_report(html, output_file)

        except Exception as e:
            self.log(f"❌ 生成HTML报告失败: {e}")

    def generate_pdf_report(self, html_content: str, html_file: str):
        """生成PDF版本报告"""
        try:
            try:
                import pdfkit
                has_pdfkit = True
            except ImportError:
                has_pdfkit = False

            if not has_pdfkit:
                try:
                    from weasyprint import HTML
                    has_weasyprint = True
                except ImportError:
                    has_weasyprint = False

            pdf_file = html_file.replace('.html', '.pdf')

            if has_pdfkit:
                # 使用 pdfkit (需要 wkhtmltopdf)
                try:
                    pdfkit.from_file(html_file, pdf_file)
                    self.log(f"✓ PDF报告已生成: {os.path.abspath(pdf_file)}")
                    return
                except Exception as e:
                    self.log(f"⚠️ pdfkit转换失败: {e}")

            if has_weasyprint:
                # 使用 weasyprint (纯Python，更可靠)
                try:
                    HTML(filename=html_file).write_pdf(pdf_file)
                    self.log(f"✓ PDF报告已生成 (weasyprint): {os.path.abspath(pdf_file)}")
                    return
                except Exception as e:
                    self.log(f"⚠️ weasyprint转换失败: {e}")

            # 如果都不可用，提示用户
            self.log("⚠️ PDF导出需要安装以下库之一:")
            self.log("   方案1: pip install pdfkit (还需安装 wkhtmltopdf)")
            self.log("   方案2: pip install weasyprint (推荐，纯Python)")
            self.log("   您可以使用浏览器打开HTML文件后，选择'打印为PDF'")

        except Exception as e:
            self.log(f"❌ 生成PDF失败: {e}")

    def _build_html_report(self, results: Dict) -> str:
        """构建HTML报告内容"""
        metrics = results.get('advanced_metrics', {})
        session_analysis = results.get('session_analysis', {})
        weekday_analysis = results.get('weekday_analysis', {})
        symbol_analysis = results.get('symbol_analysis', {})
        hourly_analysis = results.get('hourly_analysis', {})
        quarter_hourly_analysis = results.get('quarter_hourly_analysis', {})
        heatmap_data = results.get('heatmap_data', {})
        period = results.get('analysis_period', {})
        recommendations = results.get('recommendations', {})

        # 准备图表数据
        session_labels = [data['name'] for data in session_analysis.values()]
        session_profits = [data['total_profit'] for data in session_analysis.values()]
        session_trades = [data['total_trades'] for data in session_analysis.values()]
        session_winrates = [data['win_rate'] for data in session_analysis.values()]

        weekday_labels = [data['name_cn'] for data in weekday_analysis.values()]
        weekday_profits = [data['total_profit'] for data in weekday_analysis.values()]
        weekday_winrates = [data['win_rate'] for data in weekday_analysis.values()]

        symbol_labels = list(symbol_analysis.keys())[:10]
        symbol_profits = [symbol_analysis[s]['total_profit'] for s in symbol_labels]

        # 准备小时分析图表数据
        hourly_labels = [f"{hour:02d}:00" for hour in range(24)]
        hourly_profits = [hourly_analysis.get(hour, {}).get('total_profit', 0) for hour in range(24)]
        hourly_trades_count = [hourly_analysis.get(hour, {}).get('total_trades', 0) for hour in range(24)]
        hourly_winrates = [hourly_analysis.get(hour, {}).get('win_rate', 0) for hour in range(24)]
        hourly_volumes = [hourly_analysis.get(hour, {}).get('total_volume', 0) for hour in range(24)]

        html = f"""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>xQuantify Trading Analysis Report</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
    <script src="https://cdn.jsdelivr.net/npm/html2canvas@1.4.1/dist/html2canvas.min.js"></script>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}

        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Roboto', 'Oxygen', 'Ubuntu', 'Cantarell', sans-serif;
            background: #0C111D;
            padding: 0;
            color: #A3AAB9;
            line-height: 1.6;
        }}

        .container {{
            max-width: 1400px;
            margin: 0 auto;
            background: #0F1525;
            min-height: 100vh;
        }}

        .header {{
            background: linear-gradient(135deg, #0C111D 0%, #1A1F2E 100%);
            border-bottom: 2px solid #16A34A;
            color: white;
            padding: 40px;
            position: relative;
            overflow: hidden;
        }}

        .header::before {{
            content: '';
            position: absolute;
            top: 0;
            left: 0;
            right: 0;
            height: 4px;
            background: linear-gradient(90deg, #16A34A 0%, #00FF80 50%, #16A34A 100%);
            animation: shimmer 3s infinite;
        }}

        @keyframes shimmer {{
            0%, 100% {{ opacity: 0.5; }}
            50% {{ opacity: 1; }}
        }}

        .brand-logo {{
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 15px;
            margin-bottom: 20px;
        }}

        .brand-logo i {{
            font-size: 3em;
            color: #00FF80;
            animation: pulse 2s infinite;
        }}

        @keyframes pulse {{
            0%, 100% {{ transform: scale(1); }}
            50% {{ transform: scale(1.05); }}
        }}

        .brand-name {{
            font-size: 2.8em;
            font-weight: 700;
            background: linear-gradient(135deg, #16A34A 0%, #00FF80 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            background-clip: text;
            letter-spacing: -1px;
        }}

        .header h1 {{
            font-size: 2em;
            margin-bottom: 10px;
            color: white;
            font-weight: 600;
        }}

        .header .subtitle {{
            font-size: 1.2em;
            opacity: 0.9;
        }}

        .period-info {{
            background: rgba(22, 163, 74, 0.1);
            padding: 15px;
            margin-top: 20px;
            border-radius: 10px;
            border: 1px solid #2A2F3E;
            font-size: 0.95em;
            color: #A3AAB9;
        }}

        .content {{
            padding: 40px;
            background: #0C111D;
        }}

        .section {{
            margin-bottom: 50px;
            position: relative;
            overflow: hidden;
        }}

        .section-watermark {{
            position: absolute;
            top: 50%;
            left: 50%;
            transform: translate(-50%, -50%) rotate(-45deg);
            font-size: 4em;
            font-weight: 900;
            color: rgba(22, 163, 74, 0.20);
            pointer-events: none;
            white-space: nowrap;
            z-index: 999;
            user-select: none;
            letter-spacing: 0.15em;
            text-shadow: 0 0 40px rgba(22, 163, 74, 0.3),
                         0 0 10px rgba(22, 163, 74, 0.4);
            opacity: 1;
        }}

        .section > *:not(.section-watermark) {{
            position: relative;
            z-index: 1;
        }}

        .section-title {{
            font-size: 1.8em;
            color: #00FF80;
            margin-bottom: 25px;
            padding-bottom: 15px;
            border-bottom: 2px solid #2A2F3E;
            display: flex;
            align-items: center;
            font-weight: 600;
        }}

        .section-title i {{
            margin-right: 15px;
            color: #16A34A;
        }}

        .metrics-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 20px;
            margin-bottom: 30px;
        }}

        .metric-card {{
            background: #1A1F2E;
            padding: 25px;
            border-radius: 12px;
            border: 1px solid #2A2F3E;
            box-shadow: 0 4px 6px rgba(0,0,0,0.3);
            transition: all 0.3s ease;
            position: relative;
            overflow: hidden;
        }}

        .metric-card::before {{
            content: '';
            position: absolute;
            top: 0;
            left: 0;
            width: 100%;
            height: 3px;
            background: linear-gradient(90deg, #16A34A, #00FF80);
            transform: scaleX(0);
            transition: transform 0.3s ease;
        }}

        .metric-card:hover {{
            transform: translateY(-5px);
            border-color: #16A34A;
            box-shadow: 0 8px 16px rgba(22, 163, 74, 0.2);
        }}

        .metric-card:hover::before {{
            transform: scaleX(1);
        }}

        .metric-card.positive {{
            border-left: 3px solid #16A34A;
        }}

        .metric-card.negative {{
            border-left: 3px solid #ef4444;
        }}

        .metric-label {{
            font-size: 0.85em;
            color: #A3AAB9;
            margin-bottom: 10px;
            text-transform: uppercase;
            letter-spacing: 1.2px;
            font-weight: 500;
        }}

        .metric-value {{
            font-size: 2em;
            font-weight: 700;
            color: white;
        }}

        .metric-value.positive {{ color: #16A34A; }}
        .metric-value.negative {{ color: #ef4444; }}

        .chart-container {{
            position: relative;
            height: 400px;
            margin-bottom: 30px;
            background: #1A1F2E;
            padding: 25px;
            border-radius: 12px;
            border: 1px solid #2A2F3E;
            box-shadow: 0 4px 6px rgba(0,0,0,0.3);
        }}

        table {{
            width: 100%;
            border-collapse: collapse;
            background: #1A1F2E;
            border-radius: 12px;
            overflow: hidden;
            border: 1px solid #2A2F3E;
            box-shadow: 0 4px 6px rgba(0,0,0,0.3);
        }}

        thead {{
            background: linear-gradient(135deg, #16A34A 0%, #15803D 100%);
            color: white;
        }}

        th, td {{
            padding: 16px;
            text-align: left;
            color: #A3AAB9;
        }}

        th {{
            font-weight: 600;
            text-transform: uppercase;
            font-size: 0.8em;
            letter-spacing: 1.2px;
            color: white;
        }}

        tbody tr {{
            border-bottom: 1px solid #2A2F3E;
            transition: all 0.3s ease;
        }}

        tbody tr:hover {{
            background: rgba(22, 163, 74, 0.05);
        }}

        .profit-positive {{ color: #16A34A; font-weight: 600; }}
        .profit-negative {{ color: #ef4444; font-weight: 600; }}

        .winrate-high {{ color: #16A34A; font-weight: 600; }}
        .winrate-medium {{ color: #f59e0b; font-weight: 600; }}
        .winrate-low {{ color: #ef4444; font-weight: 600; }}

        .footer {{
            background: #1A1F2E;
            border-top: 2px solid #16A34A;
            padding: 40px;
            text-align: center;
            color: #A3AAB9;
            font-size: 0.95em;
        }}

        .footer strong {{
            color: #00FF80;
            font-size: 1.2em;
        }}

        .footer-logo {{
            display: inline-flex;
            align-items: center;
            gap: 10px;
            margin-bottom: 15px;
        }}

        .footer-logo i {{
            color: #00FF80;
            font-size: 1.5em;
        }}

        .download-menu-container {{
            position: fixed;
            bottom: 30px;
            right: 30px;
            z-index: 1000;
        }}

        .download-main-btn {{
            background: linear-gradient(135deg, #16A34A 0%, #00FF80 100%);
            color: white;
            border: none;
            border-radius: 50px;
            padding: 18px 35px;
            font-size: 1.1em;
            font-weight: 600;
            cursor: pointer;
            box-shadow: 0 8px 20px rgba(22, 163, 74, 0.4);
            transition: all 0.3s ease;
            display: flex;
            align-items: center;
            gap: 12px;
            width: 100%;
            justify-content: center;
        }}

        .download-main-btn:hover {{
            transform: translateY(-3px) scale(1.05);
            box-shadow: 0 12px 30px rgba(22, 163, 74, 0.6);
        }}

        .download-main-btn:active {{
            transform: translateY(-1px) scale(1.02);
        }}

        .download-main-btn:disabled {{
            opacity: 0.7;
            cursor: not-allowed;
            transform: none;
        }}

        .download-main-btn i {{
            font-size: 1.3em;
        }}

        .download-dropdown {{
            position: absolute;
            bottom: 70px;
            right: 0;
            background: #1A1F2E;
            border: 2px solid #16A34A;
            border-radius: 12px;
            box-shadow: 0 10px 30px rgba(0, 0, 0, 0.5);
            opacity: 0;
            visibility: hidden;
            transform: translateY(10px);
            transition: all 0.3s ease;
            min-width: 220px;
            overflow: hidden;
        }}

        .download-dropdown.active {{
            opacity: 1;
            visibility: visible;
            transform: translateY(0);
        }}

        .download-option {{
            padding: 16px 20px;
            color: #A3AAB9;
            cursor: pointer;
            display: flex;
            align-items: center;
            gap: 15px;
            transition: all 0.3s ease;
            border-bottom: 1px solid #2A2F3E;
            font-size: 1em;
            font-weight: 500;
        }}

        .download-option:last-child {{
            border-bottom: none;
        }}

        .download-option:hover {{
            background: rgba(22, 163, 74, 0.1);
            color: #00FF80;
            padding-left: 25px;
        }}

        .download-option i {{
            font-size: 1.3em;
            width: 25px;
            text-align: center;
        }}

        .download-option .format-name {{
            flex: 1;
        }}

        .download-option .format-desc {{
            font-size: 0.75em;
            color: #666;
        }}

        .download-progress {{
            position: fixed;
            top: 50%;
            left: 50%;
            transform: translate(-50%, -50%);
            background: rgba(26, 31, 46, 0.98);
            border: 2px solid #16A34A;
            border-radius: 16px;
            padding: 40px 60px;
            box-shadow: 0 20px 60px rgba(0, 0, 0, 0.8);
            z-index: 2000;
            display: none;
            flex-direction: column;
            align-items: center;
            gap: 20px;
            min-width: 350px;
        }}

        .download-progress.active {{
            display: flex;
        }}

        .download-progress .spinner {{
            width: 60px;
            height: 60px;
            border: 5px solid #2A2F3E;
            border-top-color: #00FF80;
            border-radius: 50%;
            animation: spin 1s linear infinite;
        }}

        @keyframes spin {{
            to {{ transform: rotate(360deg); }}
        }}

        .download-progress .progress-text {{
            color: #00FF80;
            font-size: 1.2em;
            font-weight: 600;
            text-align: center;
        }}

        .download-progress .progress-subtext {{
            color: #A3AAB9;
            font-size: 0.9em;
            text-align: center;
        }}

        @media print {{
            .download-menu-container {{
                display: none !important;
            }}
            .download-progress {{
                display: none !important;
            }}
            .section-watermark {{
                color: rgba(22, 163, 74, 0.25) !important;
                text-shadow: none !important;
            }}
        }}

        @media (max-width: 768px) {{
            .metrics-grid {{
                grid-template-columns: 1fr;
            }}

            .chart-container {{
                height: 300px;
            }}

            .download-menu-container {{
                bottom: 20px;
                right: 20px;
            }}

            .download-main-btn {{
                padding: 15px 25px;
                font-size: 1em;
            }}

            .download-dropdown {{
                min-width: 200px;
            }}

            .download-progress {{
                min-width: 300px;
                padding: 30px 40px;
            }}
        }}
    </style>
</head>
<body>
    <!-- Download Menu -->
    <div class="download-menu-container" id="downloadMenu">
        <button class="download-main-btn" onclick="toggleDownloadMenu()">
            <i class="fas fa-download"></i>
            <span>下载报告</span>
        </button>
        <div class="download-dropdown" id="downloadDropdown">
            <div class="download-option" onclick="downloadReport('pdf')">
                <i class="fas fa-file-pdf" style="color: #ef4444;"></i>
                <div class="format-name">PDF格式</div>
            </div>
            <div class="download-option" onclick="downloadReport('png')">
                <i class="fas fa-file-image" style="color: #00FF80;"></i>
                <div class="format-name">PNG图片</div>
            </div>
            <div class="download-option" onclick="downloadReport('jpg')">
                <i class="fas fa-file-image" style="color: #f59e0b;"></i>
                <div class="format-name">JPG图片</div>
            </div>
        </div>
    </div>

    <!-- Download Progress Overlay -->
    <div class="download-progress" id="downloadProgress">
        <div class="spinner"></div>
        <div class="progress-text" id="progressText">正在生成报告...</div>
        <div class="progress-subtext" id="progressSubtext">请稍候，这可能需要几秒钟</div>
    </div>

    <div class="container">
        <div class="header">
            <div class="brand-logo">
                <i class="fas fa-chart-line"></i>
                <div class="brand-name">xQuantify</div>
            </div>
            <h1>Professional Trading Analytics Report</h1>
            <div class="subtitle">数据驱动的交易决策 · Data-Driven Trading Decisions</div>
            <div class="period-info">
                📅 分析周期: {period.get('start_date', 'N/A')} 至 {period.get('end_date', 'N/A')} ({period.get('days', 0)} 天)<br>
                🌍 时区说明: 服务器时间为GMT标准时间 | 北京时间 = GMT+8
            </div>
        </div>

        <div class="content">
            <!-- 核心指标 -->
            <div class="section">
                <div class="section-watermark">xquantify.com</div>
                <h2 class="section-title"><i class="fas fa-chart-bar"></i>核心交易指标</h2>
                <div class="metrics-grid">
                    <div class="metric-card {'positive' if metrics.get('total_profit', 0) > 0 else 'negative'}">
                        <div class="metric-label">总盈利 (Total Profit)</div>
                        <div class="metric-value {'positive' if metrics.get('total_profit', 0) > 0 else 'negative'}">
                            {metrics.get('total_profit', 0):+.2f} USD
                        </div>
                    </div>

                    <div class="metric-card">
                        <div class="metric-label">总交易次数 (Total Trades)</div>
                        <div class="metric-value">{metrics.get('total_trades', 0)}</div>
                    </div>

                    <div class="metric-card">
                        <div class="metric-label">胜率 (Win Rate)</div>
                        <div class="metric-value">{metrics.get('win_rate', 0):.2f}%</div>
                    </div>

                    <div class="metric-card">
                        <div class="metric-label">盈亏比 (Profit Factor)</div>
                        <div class="metric-value">{metrics.get('profit_factor', 0):.2f}</div>
                    </div>

                    <div class="metric-card">
                        <div class="metric-label">风险回报比 (R/R Ratio)</div>
                        <div class="metric-value">{metrics.get('risk_reward_ratio', 0):.2f}</div>
                    </div>

                    <div class="metric-card negative">
                        <div class="metric-label">最大回撤 (Max Drawdown)</div>
                        <div class="metric-value negative">{metrics.get('max_drawdown', 0):.2f} USD</div>
                    </div>

                    <div class="metric-card">
                        <div class="metric-label">夏普比率 (Sharpe Ratio)</div>
                        <div class="metric-value">{metrics.get('sharpe_ratio', 0):.2f}</div>
                    </div>

                    <div class="metric-card">
                        <div class="metric-label">期望值 (Expectancy)</div>
                        <div class="metric-value {'positive' if metrics.get('expectancy', 0) > 0 else 'negative'}">
                            {metrics.get('expectancy', 0):+.2f} USD
                        </div>
                    </div>

                    <div class="metric-card positive">
                        <div class="metric-label">最大连胜 (Max Consecutive Wins)</div>
                        <div class="metric-value">{metrics.get('max_consecutive_wins', 0)}</div>
                    </div>

                    <div class="metric-card negative">
                        <div class="metric-label">最大连亏 (Max Consecutive Losses)</div>
                        <div class="metric-value">{metrics.get('max_consecutive_losses', 0)}</div>
                    </div>
                </div>
            </div>

            <!-- 交易时段分析 -->
            <div class="section">
                <div class="section-watermark">xquantify.com</div>
                <h2 class="section-title"><i class="fas fa-globe"></i>交易时段分析 (Session Analysis)</h2>

                <div style="background: rgba(22, 163, 74, 0.1); padding: 15px; border-radius: 8px; margin-bottom: 20px; border: 1px solid #2A2F3E;">
                    <p style="color: #A3AAB9; margin: 0;">
                        <i class="fas fa-info-circle" style="color: #16A34A;"></i>
                        <strong>时段说明</strong>：所有交易时段基于GMT标准时间 |
                        悉尼(21:00-06:00 GMT = 05:00-14:00 北京) |
                        东京(00:00-09:00 GMT = 08:00-17:00 北京) |
                        伦敦(07:00-16:00 GMT = 15:00-00:00 北京) |
                        纽约(12:00-21:00 GMT = 20:00-05:00 北京)
                    </p>
                </div>

                <div class="chart-container">
                    <canvas id="sessionProfitChart"></canvas>
                </div>
                <div class="chart-container">
                    <canvas id="sessionWinRateChart"></canvas>
                </div>

                <table>
                    <thead>
                        <tr>
                            <th>交易时段</th>
                            <th>交易次数</th>
                            <th>盈利交易</th>
                            <th>亏损交易</th>
                            <th>胜率</th>
                            <th>总盈利</th>
                            <th>平均盈利</th>
                            <th>盈亏比</th>
                        </tr>
                    </thead>
                    <tbody>
                        {''.join([f'''
                        <tr>
                            <td><strong>{data['name']}</strong></td>
                            <td>{data['total_trades']}</td>
                            <td style="color: #10b981;">{data['winning_trades']}</td>
                            <td style="color: #ef4444;">{data['losing_trades']}</td>
                            <td class="{'winrate-high' if data['win_rate'] >= 60 else 'winrate-medium' if data['win_rate'] >= 50 else 'winrate-low'}">{data['win_rate']:.2f}%</td>
                            <td class="{'profit-positive' if data['total_profit'] > 0 else 'profit-negative'}">{data['total_profit']:+.2f}</td>
                            <td class="{'profit-positive' if data['avg_profit'] > 0 else 'profit-negative'}">{data['avg_profit']:+.2f}</td>
                            <td>{data['profit_factor']:.2f}</td>
                        </tr>
                        ''' for session_id, data in session_analysis.items()])}
                    </tbody>
                </table>
            </div>

            <!-- 星期分析 -->
            <div class="section">
                <div class="section-watermark">xquantify.com</div>
                <h2 class="section-title"><i class="fas fa-calendar-week"></i>交易日分析 (Weekday Analysis)</h2>
                <div class="chart-container">
                    <canvas id="weekdayProfitChart"></canvas>
                </div>

                <table>
                    <thead>
                        <tr>
                            <th>星期</th>
                            <th>交易次数</th>
                            <th>盈利交易</th>
                            <th>亏损交易</th>
                            <th>胜率</th>
                            <th>总盈利</th>
                            <th>平均盈利</th>
                        </tr>
                    </thead>
                    <tbody>
                        {''.join([f'''
                        <tr>
                            <td><strong>{data['name_cn']} ({data['name_en']})</strong></td>
                            <td>{data['total_trades']}</td>
                            <td style="color: #10b981;">{data['winning_trades']}</td>
                            <td style="color: #ef4444;">{data['losing_trades']}</td>
                            <td class="{'winrate-high' if data['win_rate'] >= 60 else 'winrate-medium' if data['win_rate'] >= 50 else 'winrate-low'}">{data['win_rate']:.2f}%</td>
                            <td class="{'profit-positive' if data['total_profit'] > 0 else 'profit-negative'}">{data['total_profit']:+.2f}</td>
                            <td class="{'profit-positive' if data['avg_profit'] > 0 else 'profit-negative'}">{data['avg_profit']:+.2f}</td>
                        </tr>
                        ''' for weekday, data in sorted(weekday_analysis.items())])}
                    </tbody>
                </table>
            </div>

            <!-- 品种分析 -->
            <div class="section">
                <div class="section-watermark">xquantify.com</div>
                <h2 class="section-title"><i class="fas fa-coins"></i>交易品种分析 (Symbol Analysis)</h2>
                <div class="chart-container">
                    <canvas id="symbolProfitChart"></canvas>
                </div>

                <table>
                    <thead>
                        <tr>
                            <th>品种</th>
                            <th>交易次数</th>
                            <th>盈利交易</th>
                            <th>亏损交易</th>
                            <th>胜率</th>
                            <th>总盈利</th>
                            <th>平均盈利</th>
                        </tr>
                    </thead>
                    <tbody>
                        {''.join([f'''
                        <tr>
                            <td><strong>{symbol}</strong></td>
                            <td>{data['total_trades']}</td>
                            <td style="color: #16A34A;">{data['winning_trades']}</td>
                            <td style="color: #ef4444;">{data['losing_trades']}</td>
                            <td class="{'winrate-high' if data['win_rate'] >= 60 else 'winrate-medium' if data['win_rate'] >= 50 else 'winrate-low'}">{data['win_rate']:.2f}%</td>
                            <td class="{'profit-positive' if data['total_profit'] > 0 else 'profit-negative'}">{data['total_profit']:+.2f}</td>
                            <td class="{'profit-positive' if data['avg_profit'] > 0 else 'profit-negative'}">{data['avg_profit']:+.2f}</td>
                        </tr>
                        ''' for symbol, data in symbol_analysis.items()])}
                    </tbody>
                </table>
            </div>

            <!-- 时间精细分析 -->
            <div class="section">
                <div class="section-watermark">xquantify.com</div>
                <h2 class="section-title"><i class="fas fa-clock"></i>时间精细分析 (Precision Time Analysis)</h2>

                <!-- 24小时分析 -->
                <div style="margin-bottom: 40px;">
                    <h3 style="color: #00FF80; font-size: 1.3em; margin-bottom: 20px;"><i class="fas fa-chart-bar"></i> 24小时交易分布</h3>

                    <div style="background: rgba(22, 163, 74, 0.1); padding: 15px; border-radius: 8px; margin-bottom: 20px; border: 1px solid #2A2F3E;">
                        <p style="color: #A3AAB9; margin: 0;">
                            <i class="fas fa-info-circle" style="color: #16A34A;"></i>
                            <strong>时区说明</strong>：表格显示GMT服务器时间，括号内为对应的北京时间（GMT+8）
                        </p>
                    </div>

                    <div class="chart-container">
                        <canvas id="hourlyProfitChart"></canvas>
                    </div>

                    <div class="chart-container" style="margin-top: 20px;">
                        <canvas id="hourlyTradesChart"></canvas>
                    </div>

                    <table style="margin-top: 25px;">
                        <thead>
                            <tr>
                                <th>GMT时间</th>
                                <th>北京时间</th>
                                <th>交易次数</th>
                                <th>盈利交易</th>
                                <th>亏损交易</th>
                                <th>胜率</th>
                                <th>总盈利</th>
                                <th>平均盈利</th>
                                <th>总手数</th>
                            </tr>
                        </thead>
                        <tbody>
                            {''.join([f'''
                            <tr style="{'background: rgba(22, 163, 74, 0.1);' if data.get('total_trades', 0) > 0 and data.get('total_profit', 0) > 0 else ''}">
                                <td><strong>{hour:02d}:00</strong></td>
                                <td style="color: #00FF80;"><strong>{(hour+8)%24:02d}:00</strong></td>
                                <td>{data.get('total_trades', 0)}</td>
                                <td style="color: #16A34A;">{data.get('winning_trades', 0)}</td>
                                <td style="color: #ef4444;">{data.get('losing_trades', 0)}</td>
                                <td class="{'winrate-high' if data.get('win_rate', 0) >= 60 else 'winrate-medium' if data.get('win_rate', 0) >= 50 else 'winrate-low'}">{data.get('win_rate', 0):.2f}%</td>
                                <td class="{'profit-positive' if data.get('total_profit', 0) > 0 else 'profit-negative'}">{data.get('total_profit', 0):+.2f}</td>
                                <td class="{'profit-positive' if data.get('avg_profit', 0) > 0 else 'profit-negative'}">{data.get('avg_profit', 0):+.2f}</td>
                                <td>{data.get('total_volume', 0):.2f}</td>
                            </tr>
                            ''' for hour, data in sorted(hourly_analysis.items())])}
                        </tbody>
                    </table>
                </div>

                <!-- 15分钟级别分析 -->
                <div style="margin-top: 50px;">
                    <h3 style="color: #00FF80; font-size: 1.3em; margin-bottom: 20px;"><i class="fas fa-microscope"></i> 15分钟级别超精细分析 (96个时段)</h3>

                    <div style="background: rgba(22, 163, 74, 0.1); padding: 15px; border-radius: 8px; margin-bottom: 20px; border: 1px solid #2A2F3E;">
                        <p style="color: #A3AAB9; margin: 0;">
                            <i class="fas fa-info-circle" style="color: #16A34A;"></i>
                            <strong>超精细时段分析</strong>：将24小时划分为96个15分钟时段，精确识别每个时段的交易规律和盈利模式。
                        </p>
                    </div>

                    <table style="font-size: 0.9em;">
                        <thead>
                            <tr>
                                <th>时段 (GMT)</th>
                                <th>交易次数</th>
                                <th>盈利交易</th>
                                <th>胜率</th>
                                <th>总盈利</th>
                                <th>总手数</th>
                            </tr>
                        </thead>
                        <tbody>
                            {''.join([f'''
                            <tr style="{'background: rgba(22, 163, 74, 0.15); font-weight: 500;' if data.get('total_trades', 0) >= 3 and data.get('win_rate', 0) >= 60 else ''}">
                                <td><strong>{data['time_label']}</strong></td>
                                <td>{data.get('total_trades', 0)}</td>
                                <td style="color: #16A34A;">{data.get('winning_trades', 0)}</td>
                                <td class="{'winrate-high' if data.get('win_rate', 0) >= 60 else 'winrate-medium' if data.get('win_rate', 0) >= 50 else ''}">{data.get('win_rate', 0):.1f}%</td>
                                <td class="{'profit-positive' if data.get('total_profit', 0) > 0 else 'profit-negative' if data.get('total_profit', 0) < 0 else ''}">{data.get('total_profit', 0):+.2f}</td>
                                <td>{data.get('total_volume', 0):.2f}</td>
                            </tr>
                            ''' if data.get('total_trades', 0) > 0 else '' for time_label, data in sorted(quarter_hourly_analysis.items())])}
                        </tbody>
                    </table>
                </div>

                <!-- 热力图 -->
                <div style="margin-top: 50px;">
                    <h3 style="color: #00FF80; font-size: 1.3em; margin-bottom: 20px;"><i class="fas fa-fire"></i> 交易活动热力图 (7天 × 24小时)</h3>

                    <div style="background: rgba(22, 163, 74, 0.1); padding: 15px; border-radius: 8px; margin-bottom: 20px; border: 1px solid #2A2F3E;">
                        <p style="color: #A3AAB9; margin: 0;">
                            <i class="fas fa-info-circle" style="color: #16A34A;"></i>
                            <strong>热力图说明</strong>：颜色越深表示该时段交易活动越活跃。可直观识别一周内不同时段的交易模式和规律。
                        </p>
                    </div>

                    <div class="chart-container" style="height: 400px;">
                        <canvas id="heatmapChart"></canvas>
                    </div>
                </div>
            </div>

            <!-- 智能交易建议 -->
            <div class="section">
                <div class="section-watermark">xquantify.com</div>
                <h2 class="section-title"><i class="fas fa-brain"></i>AI智能交易建议 (Intelligent Trading Recommendations)</h2>

                <div style="background: linear-gradient(135deg, rgba(22, 163, 74, 0.15), rgba(0, 255, 128, 0.05)); padding: 20px; border-radius: 12px; margin-bottom: 30px; border: 2px solid #16A34A;">
                    <p style="color: #00FF80; margin: 0; font-size: 1.1em; font-weight: 600;">
                        <i class="fas fa-lightbulb" style="color: #f59e0b;"></i>
                        <strong>xQuantify AI分析引擎</strong>基于您的历史交易数据，生成以下专业建议和交易优化策略
                    </p>
                </div>

                <!-- 最佳交易时段 -->
                <div style="margin-bottom: 40px;">
                    <h3 style="color: #00FF80; font-size: 1.3em; margin-bottom: 20px;">
                        <i class="fas fa-clock" style="color: #16A34A;"></i> 推荐交易时段 (精确到小时)
                    </h3>

                    <div style="background: rgba(22, 163, 74, 0.05); padding: 20px; border-radius: 10px; border: 1px solid #2A2F3E; margin-bottom: 20px;">
                        <h4 style="color: #00FF80; margin-bottom: 15px;">✓ 最佳交易小时（Top 5）</h4>
                        {''.join([f'''
                        <div style="background: #1A1F2E; padding: 15px; border-radius: 8px; margin-bottom: 10px; border-left: 4px solid #16A34A;">
                            <div style="display: flex; justify-content: space-between; align-items: center;">
                                <div>
                                    <strong style="color: #00FF80; font-size: 1.1em;">
                                        GMT {hour['hour_gmt']:02d}:00 (北京时间 {hour['hour_beijing']:02d}:00)
                                    </strong>
                                    <p style="color: #A3AAB9; margin: 5px 0 0 0; font-size: 0.9em;">
                                        交易{hour['trades']}笔 · 胜率{hour['win_rate']:.1f}% · 总盈利{hour['profit']:+.2f} USD · 平均{hour['avg_profit']:+.2f} USD/笔
                                    </p>
                                </div>
                                <div style="background: rgba(22, 163, 74, 0.2); padding: 8px 15px; border-radius: 20px;">
                                    <i class="fas fa-trophy" style="color: #f59e0b;"></i>
                                </div>
                            </div>
                        </div>
                        ''' for hour in recommendations.get('best_hours', [])])}

                        {'<h4 style="color: #ef4444; margin-top: 25px; margin-bottom: 15px;">✗ 应避免的交易小时</h4>' + ''.join([f"""
                        <div style="background: #1A1F2E; padding: 15px; border-radius: 8px; margin-bottom: 10px; border-left: 4px solid #ef4444;">
                            <div style="display: flex; justify-content: space-between; align-items: center;">
                                <div>
                                    <strong style="color: #ef4444; font-size: 1.1em;">
                                        GMT {hour['hour_gmt']:02d}:00 (北京时间 {hour['hour_beijing']:02d}:00)
                                    </strong>
                                    <p style="color: #A3AAB9; margin: 5px 0 0 0; font-size: 0.9em;">
                                        交易{hour['trades']}笔 · 胜率{hour['win_rate']:.1f}% · 总亏损{hour['loss']:+.2f} USD
                                    </p>
                                </div>
                                <div style="background: rgba(239, 68, 68, 0.2); padding: 8px 15px; border-radius: 20px;">
                                    <i class="fas fa-exclamation-triangle" style="color: #ef4444;"></i>
                                </div>
                            </div>
                        </div>
                        """ for hour in recommendations.get('avoid_hours', [])]) if len(recommendations.get('avoid_hours', [])) > 0 else ''}
                    </div>
                </div>

                <!-- 最佳交易日 -->
                <div style="margin-bottom: 40px;">
                    <h3 style="color: #00FF80; font-size: 1.3em; margin-bottom: 20px;">
                        <i class="fas fa-calendar-check" style="color: #16A34A;"></i> 推荐交易日
                    </h3>

                    <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 15px;">
                        {''.join([f'''
                        <div style="background: linear-gradient(135deg, #1A1F2E, #0F1525); padding: 20px; border-radius: 12px; border: 2px solid #16A34A;">
                            <div style="text-align: center;">
                                <i class="fas fa-star" style="color: #f59e0b; font-size: 2em;"></i>
                                <h4 style="color: #00FF80; margin: 10px 0;">{day['day']} ({day['day_en']})</h4>
                                <p style="color: #A3AAB9; font-size: 0.9em;">
                                    交易{day['trades']}笔<br>
                                    胜率{day['win_rate']:.1f}%<br>
                                    总盈利<span style="color: #16A34A; font-weight: 600;">{day['profit']:+.2f} USD</span>
                                </p>
                            </div>
                        </div>
                        ''' for day in recommendations.get('best_days', [])])}
                    </div>
                </div>

                <!-- 最佳交易时段 -->
                {'''
                <div style="margin-bottom: 40px;">
                    <h3 style="color: #00FF80; font-size: 1.3em; margin-bottom: 20px;">
                        <i class="fas fa-globe-americas" style="color: #16A34A;"></i> 最佳市场时段
                    </h3>

                    <table>
                        <thead>
                            <tr>
                                <th>市场时段</th>
                                <th>交易次数</th>
                                <th>胜率</th>
                                <th>总盈利</th>
                                <th>盈亏比</th>
                                <th>评级</th>
                            </tr>
                        </thead>
                        <tbody>''' + ''.join([f"""
                            <tr style="background: rgba(22, 163, 74, 0.1);">
                                <td><strong style="color: #00FF80;">{session['session']}</strong></td>
                                <td>{session['trades']}</td>
                                <td class="winrate-high">{session['win_rate']:.2f}%</td>
                                <td class="profit-positive">{session['profit']:+.2f}</td>
                                <td>{session['profit_factor']:.2f}</td>
                                <td>
                                    <span style="background: #16A34A; padding: 5px 12px; border-radius: 15px; font-size: 0.85em; font-weight: 600;">
                                        优秀
                                    </span>
                                </td>
                            </tr>
                            """ for session in recommendations.get('optimal_sessions', [])]) + '''
                        </tbody>
                    </table>
                </div>
                ''' if len(recommendations.get('optimal_sessions', [])) > 0 else ''}

                <!-- 风险警告 -->
                {'''
                <div style="margin-bottom: 40px;">
                    <h3 style="color: #ef4444; font-size: 1.3em; margin-bottom: 20px;">
                        <i class="fas fa-exclamation-circle" style="color: #ef4444;"></i> 风险警告
                    </h3>

                    <div style="background: rgba(239, 68, 68, 0.1); padding: 20px; border-radius: 10px; border: 2px solid #ef4444;">''' + ''.join([f"""
                        <div style="padding: 12px; margin-bottom: 10px; background: rgba(239, 68, 68, 0.05); border-radius: 8px;">
                            <p style="color: #ef4444; margin: 0; font-size: 1.05em; font-weight: 500;">
                                {warning}
                            </p>
                        </div>
                        """ for warning in recommendations.get('risk_warnings', [])]) + '''
                    </div>
                </div>
                ''' if len(recommendations.get('risk_warnings', [])) > 0 else ''}

                <!-- 战略建议 -->
                <div style="margin-bottom: 40px;">
                    <h3 style="color: #00FF80; font-size: 1.3em; margin-bottom: 20px;">
                        <i class="fas fa-chess-queen" style="color: #16A34A;"></i> 专业战略建议
                    </h3>

                    <div style="background: linear-gradient(135deg, rgba(22, 163, 74, 0.1), rgba(0, 255, 128, 0.05)); padding: 20px; border-radius: 10px; border: 1px solid #16A34A;">
                        {''.join([f'''
                        <div style="padding: 15px; margin-bottom: 12px; background: #1A1F2E; border-radius: 8px; border-left: 4px solid {'#16A34A' if '✓' in advice else '#ef4444'};">
                            <p style="color: #A3AAB9; margin: 0; font-size: 1.05em; line-height: 1.6;">
                                {advice}
                            </p>
                        </div>
                        ''' for advice in recommendations.get('strategic_advice', [])])}
                    </div>
                </div>

                <!-- xQuantify AI 标识 -->
                <div style="text-align: center; padding: 30px; background: linear-gradient(135deg, #0F1525, #1A1F2E); border-radius: 12px; border: 2px solid #16A34A;">
                    <i class="fas fa-robot" style="font-size: 3em; color: #00FF80; margin-bottom: 15px;"></i>
                    <h4 style="color: #00FF80; margin: 10px 0;">Powered by xQuantify AI Analytics Engine</h4>
                    <p style="color: #A3AAB9; margin: 0; font-size: 0.9em;">
                        智能分析 · 精准预测 · 数据驱动决策
                    </p>
                </div>
            </div>
        </div>

        <div class="footer">
            <div class="footer-logo">
                <i class="fas fa-chart-line"></i>
                <strong>xQuantify</strong>
            </div>
            <p>Professional Trading Analytics Platform</p>
            <p style="color: #A3AAB9; margin-top: 10px;">专业量化交易分析平台 · 数据驱动交易决策</p>
            <p style="margin-top: 15px; font-size: 0.85em;">
                📅 报告生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} GMT
                <span style="color: #00FF80;">({(datetime.now() + timedelta(hours=8)).strftime('%Y-%m-%d %H:%M:%S')} 北京时间)</span>
            </p>
            <p style="margin-top: 5px; font-size: 0.85em; color: #2A2F3E;">Powered by <span style="color: #16A34A;">xQuantify Analytics Engine</span></p>
        </div>
    </div>

    <script>
        // Chart.js 全局配置
        Chart.defaults.color = '#A3AAB9';
        Chart.defaults.borderColor = '#2A2F3E';

        // 交易时段盈利图表
        new Chart(document.getElementById('sessionProfitChart'), {{
            type: 'bar',
            data: {{
                labels: {json.dumps(session_labels)},
                datasets: [{{
                    label: '总盈利 (USD)',
                    data: {json.dumps(session_profits)},
                    backgroundColor: {json.dumps([f'rgba({22 if p >= 0 else 239}, {163 if p >= 0 else 68}, {74 if p >= 0 else 68}, 0.8)' for p in session_profits])},
                    borderColor: {json.dumps([f'rgb({22 if p >= 0 else 239}, {163 if p >= 0 else 68}, {74 if p >= 0 else 68})' for p in session_profits])},
                    borderWidth: 2
                }}]
            }},
            options: {{
                responsive: true,
                maintainAspectRatio: false,
                plugins: {{
                    title: {{ display: true, text: '各时段总盈利对比', font: {{ size: 16, weight: 'bold' }}, color: '#00FF80' }},
                    legend: {{ display: false }}
                }},
                scales: {{
                    y: {{
                        beginAtZero: true,
                        title: {{ display: true, text: '盈利 (USD)', color: '#A3AAB9' }},
                        grid: {{ color: '#2A2F3E' }},
                        ticks: {{ color: '#A3AAB9' }}
                    }},
                    x: {{
                        grid: {{ color: '#2A2F3E' }},
                        ticks: {{ color: '#A3AAB9' }}
                    }}
                }}
            }}
        }});

        // 交易时段胜率图表
        new Chart(document.getElementById('sessionWinRateChart'), {{
            type: 'radar',
            data: {{
                labels: {json.dumps(session_labels)},
                datasets: [{{
                    label: '胜率 (%)',
                    data: {json.dumps(session_winrates)},
                    backgroundColor: 'rgba(22, 163, 74, 0.2)',
                    borderColor: '#00FF80',
                    borderWidth: 3,
                    pointBackgroundColor: '#16A34A',
                    pointBorderColor: '#00FF80',
                    pointHoverBackgroundColor: '#00FF80',
                    pointHoverBorderColor: '#fff'
                }}]
            }},
            options: {{
                responsive: true,
                maintainAspectRatio: false,
                plugins: {{
                    title: {{ display: true, text: '各时段胜率雷达图', font: {{ size: 16, weight: 'bold' }}, color: '#00FF80' }},
                    legend: {{ labels: {{ color: '#A3AAB9' }} }}
                }},
                scales: {{
                    r: {{
                        beginAtZero: true,
                        max: 100,
                        ticks: {{ stepSize: 20, color: '#A3AAB9', backdropColor: 'transparent' }},
                        grid: {{ color: '#2A2F3E' }},
                        angleLines: {{ color: '#2A2F3E' }},
                        pointLabels: {{ color: '#A3AAB9' }}
                    }}
                }}
            }}
        }});

        // 星期盈利图表
        new Chart(document.getElementById('weekdayProfitChart'), {{
            type: 'line',
            data: {{
                labels: {json.dumps(weekday_labels)},
                datasets: [{{
                    label: '总盈利 (USD)',
                    data: {json.dumps(weekday_profits)},
                    backgroundColor: 'rgba(22, 163, 74, 0.1)',
                    borderColor: '#16A34A',
                    borderWidth: 3,
                    fill: true,
                    tension: 0.4,
                    pointRadius: 6,
                    pointHoverRadius: 8,
                    pointBackgroundColor: '#00FF80',
                    pointBorderColor: '#16A34A',
                    pointBorderWidth: 2
                }}]
            }},
            options: {{
                responsive: true,
                maintainAspectRatio: false,
                plugins: {{
                    title: {{ display: true, text: '每周盈利趋势', font: {{ size: 16, weight: 'bold' }}, color: '#00FF80' }},
                    legend: {{ display: false }}
                }},
                scales: {{
                    y: {{
                        beginAtZero: true,
                        title: {{ display: true, text: '盈利 (USD)', color: '#A3AAB9' }},
                        grid: {{ color: '#2A2F3E' }},
                        ticks: {{ color: '#A3AAB9' }}
                    }},
                    x: {{
                        grid: {{ color: '#2A2F3E' }},
                        ticks: {{ color: '#A3AAB9' }}
                    }}
                }}
            }}
        }});

        // 品种盈利图表
        new Chart(document.getElementById('symbolProfitChart'), {{
            type: 'bar',
            data: {{
                labels: {json.dumps(symbol_labels)},
                datasets: [{{
                    label: '总盈利 (USD)',
                    data: {json.dumps(symbol_profits)},
                    backgroundColor: 'rgba(22, 163, 74, 0.8)',
                    borderColor: '#16A34A',
                    borderWidth: 2
                }}]
            }},
            options: {{
                responsive: true,
                maintainAspectRatio: false,
                indexAxis: 'y',
                plugins: {{
                    title: {{ display: true, text: '各品种盈利排名（Top 10）', font: {{ size: 16, weight: 'bold' }}, color: '#00FF80' }},
                    legend: {{ display: false }}
                }},
                scales: {{
                    x: {{
                        beginAtZero: true,
                        title: {{ display: true, text: '盈利 (USD)', color: '#A3AAB9' }},
                        grid: {{ color: '#2A2F3E' }},
                        ticks: {{ color: '#A3AAB9' }}
                    }},
                    y: {{
                        grid: {{ color: '#2A2F3E' }},
                        ticks: {{ color: '#A3AAB9' }}
                    }}
                }}
            }}
        }});

        // 24小时盈利图表
        new Chart(document.getElementById('hourlyProfitChart'), {{
            type: 'bar',
            data: {{
                labels: {json.dumps(hourly_labels)},
                datasets: [{{
                    label: '总盈利 (USD)',
                    data: {json.dumps(hourly_profits)},
                    backgroundColor: {json.dumps([f'rgba({22 if p >= 0 else 239}, {163 if p >= 0 else 68}, {74 if p >= 0 else 68}, 0.8)' for p in hourly_profits])},
                    borderColor: {json.dumps([f'rgb({22 if p >= 0 else 239}, {163 if p >= 0 else 68}, {74 if p >= 0 else 68})' for p in hourly_profits])},
                    borderWidth: 2
                }}]
            }},
            options: {{
                responsive: true,
                maintainAspectRatio: false,
                plugins: {{
                    title: {{ display: true, text: '24小时盈利分布', font: {{ size: 16, weight: 'bold' }}, color: '#00FF80' }},
                    legend: {{ display: false }},
                    tooltip: {{
                        callbacks: {{
                            label: function(context) {{
                                return '盈利: ' + context.parsed.y.toFixed(2) + ' USD';
                            }}
                        }}
                    }}
                }},
                scales: {{
                    y: {{
                        beginAtZero: true,
                        title: {{ display: true, text: '盈利 (USD)', color: '#A3AAB9' }},
                        grid: {{ color: '#2A2F3E' }},
                        ticks: {{ color: '#A3AAB9' }}
                    }},
                    x: {{
                        grid: {{ color: '#2A2F3E' }},
                        ticks: {{ color: '#A3AAB9', maxRotation: 90, minRotation: 45 }}
                    }}
                }}
            }}
        }});

        // 24小时交易次数图表
        new Chart(document.getElementById('hourlyTradesChart'), {{
            type: 'line',
            data: {{
                labels: {json.dumps(hourly_labels)},
                datasets: [{{
                    label: '交易次数',
                    data: {json.dumps(hourly_trades_count)},
                    backgroundColor: 'rgba(0, 255, 128, 0.1)',
                    borderColor: '#00FF80',
                    borderWidth: 3,
                    fill: true,
                    tension: 0.4,
                    pointRadius: 4,
                    pointHoverRadius: 7,
                    pointBackgroundColor: '#16A34A',
                    pointBorderColor: '#00FF80',
                    pointBorderWidth: 2
                }}]
            }},
            options: {{
                responsive: true,
                maintainAspectRatio: false,
                plugins: {{
                    title: {{ display: true, text: '24小时交易活动分布', font: {{ size: 16, weight: 'bold' }}, color: '#00FF80' }},
                    legend: {{ display: false }},
                    tooltip: {{
                        callbacks: {{
                            label: function(context) {{
                                return '交易次数: ' + context.parsed.y;
                            }}
                        }}
                    }}
                }},
                scales: {{
                    y: {{
                        beginAtZero: true,
                        title: {{ display: true, text: '交易次数', color: '#A3AAB9' }},
                        grid: {{ color: '#2A2F3E' }},
                        ticks: {{ color: '#A3AAB9', stepSize: 1 }}
                    }},
                    x: {{
                        grid: {{ color: '#2A2F3E' }},
                        ticks: {{ color: '#A3AAB9', maxRotation: 90, minRotation: 45 }}
                    }}
                }}
            }}
        }});

        // 热力图数据准备
        const heatmapTradesData = {json.dumps(heatmap_data.get('trades', [[0]*24]*7))};
        const heatmapProfitData = {json.dumps(heatmap_data.get('profit', [[0]*24]*7))};
        const dayLabels = ['周日', '周一', '周二', '周三', '周四', '周五', '周六'];

        // 将矩阵数据转换为散点图格式
        const scatterData = [];
        const maxTrades = Math.max(...heatmapTradesData.flat());

        for (let day = 0; day < 7; day++) {{
            for (let hour = 0; hour < 24; hour++) {{
                const trades = heatmapTradesData[day][hour];
                const profit = heatmapProfitData[day][hour];

                // Always add data points, even if no trades (for complete grid)
                scatterData.push({{
                    x: hour,
                    y: day,
                    r: trades > 0 ? Math.max(5, Math.sqrt(trades / maxTrades * 100) * 3 + 8) : 3,  // Dynamic bubble size
                    trades: trades,
                    profit: profit
                }});
            }}
        }}

        // 热力图（使用气泡图）
        new Chart(document.getElementById('heatmapChart'), {{
            type: 'bubble',
            data: {{
                datasets: [{{
                    label: '交易活动',
                    data: scatterData,
                    backgroundColor: scatterData.map(d => d.profit >= 0 ?
                        'rgba(22, 163, 74, ' + (0.3 + Math.min(d.trades * 0.1, 0.5)) + ')' :
                        'rgba(239, 68, 68, ' + (0.3 + Math.min(d.trades * 0.1, 0.5)) + ')'
                    ),
                    borderColor: scatterData.map(d => d.profit >= 0 ? '#16A34A' : '#ef4444'),
                    borderWidth: 2
                }}]
            }},
            options: {{
                responsive: true,
                maintainAspectRatio: false,
                plugins: {{
                    title: {{
                        display: true,
                        text: '交易活动热力图 - 气泡大小代表交易次数，颜色代表盈亏',
                        font: {{ size: 14, weight: 'bold' }},
                        color: '#00FF80'
                    }},
                    legend: {{ display: false }},
                    tooltip: {{
                        callbacks: {{
                            label: function(context) {{
                                const data = context.raw;
                                return [
                                    dayLabels[data.y] + ' ' + data.x + ':00',
                                    '交易次数: ' + data.trades,
                                    '盈利: ' + data.profit.toFixed(2) + ' USD'
                                ];
                            }}
                        }}
                    }}
                }},
                scales: {{
                    x: {{
                        type: 'linear',
                        min: -0.5,
                        max: 23.5,
                        title: {{ display: true, text: '小时 (GMT)', color: '#A3AAB9' }},
                        ticks: {{
                            stepSize: 1,
                            color: '#A3AAB9',
                            callback: function(value) {{
                                return value >= 0 && value < 24 ? value + ':00' : '';
                            }}
                        }},
                        grid: {{ color: '#2A2F3E' }}
                    }},
                    y: {{
                        type: 'linear',
                        min: -0.5,
                        max: 6.5,
                        reverse: false,
                        title: {{ display: true, text: '星期', color: '#A3AAB9' }},
                        ticks: {{
                            stepSize: 1,
                            color: '#A3AAB9',
                            callback: function(value) {{
                                return value >= 0 && value < 7 ? dayLabels[value] : '';
                            }}
                        }},
                        grid: {{ color: '#2A2F3E' }}
                    }}
                }}
            }}
        }});

        // Toggle Download Menu
        function toggleDownloadMenu() {{
            const dropdown = document.getElementById('downloadDropdown');
            dropdown.classList.toggle('active');
        }}

        // Close dropdown when clicking outside
        document.addEventListener('click', function(e) {{
            const menu = document.getElementById('downloadMenu');
            const dropdown = document.getElementById('downloadDropdown');
            if (!menu.contains(e.target)) {{
                dropdown.classList.remove('active');
            }}
        }});

        // Show/Hide progress overlay
        function showProgress(text, subtext) {{
            const progress = document.getElementById('downloadProgress');
            const progressText = document.getElementById('progressText');
            const progressSubtext = document.getElementById('progressSubtext');

            progressText.textContent = text;
            progressSubtext.textContent = subtext;
            progress.classList.add('active');
        }}

        function hideProgress() {{
            const progress = document.getElementById('downloadProgress');
            progress.classList.remove('active');
        }}

        // Main Download Function
        async function downloadReport(format) {{
            // Close dropdown
            document.getElementById('downloadDropdown').classList.remove('active');

            try {{
                if (format === 'pdf') {{
                    await downloadPDF();
                }} else if (format === 'png') {{
                    await downloadImage('png');
                }} else if (format === 'jpg') {{
                    await downloadImage('jpeg');
                }}
            }} catch (error) {{
                console.error('Download error:', error);
                alert('下载失败，请重试。错误信息：' + error.message);
                hideProgress();
            }}
        }}

        // PDF Download Function
        async function downloadPDF() {{
            showProgress('正在生成PDF...', '使用浏览器打印功能，请在打印对话框中选择"另存为PDF"');

            // Add print-optimized styles
            const style = document.createElement('style');
            style.id = 'print-style';
            style.textContent = `
                @media print {{
                    body {{
                        background: white;
                    }}
                    .container {{
                        max-width: 100%;
                        box-shadow: none;
                    }}
                    .chart-container {{
                        page-break-inside: avoid;
                        break-inside: avoid;
                    }}
                    .section {{
                        page-break-inside: avoid;
                        break-inside: avoid;
                    }}
                    table {{
                        page-break-inside: avoid;
                        break-inside: avoid;
                    }}
                    .metrics-grid {{
                        page-break-inside: avoid;
                        break-inside: avoid;
                    }}
                }}
            `;
            document.head.appendChild(style);

            // Trigger print dialog
            setTimeout(() => {{
                window.print();

                // Cleanup after print
                setTimeout(() => {{
                    hideProgress();
                    const printStyle = document.getElementById('print-style');
                    if (printStyle) {{
                        printStyle.remove();
                    }}
                }}, 500);
            }}, 300);
        }}

        // Image Download Function (PNG/JPG)
        async function downloadImage(format) {{
            const formatName = format === 'png' ? 'PNG' : 'JPG';
            showProgress(`正在生成${{formatName}}图片...`, '正在捕获页面内容，请稍候...');

            try {{
                // Get the container element
                const container = document.querySelector('.container');

                // Wait a bit for any animations to complete
                await new Promise(resolve => setTimeout(resolve, 500));

                // Configure html2canvas options for high quality
                const canvas = await html2canvas(container, {{
                    scale: 2, // 2x resolution for high quality
                    useCORS: true,
                    allowTaint: true,
                    backgroundColor: '#0C111D', // Match body background
                    logging: false,
                    windowWidth: container.scrollWidth,
                    windowHeight: container.scrollHeight,
                    scrollX: 0,
                    scrollY: -window.scrollY,
                    onclone: function(clonedDoc) {{
                        // Ensure all elements are visible in the clone
                        const clonedContainer = clonedDoc.querySelector('.container');
                        if (clonedContainer) {{
                            clonedContainer.style.transform = 'none';
                            clonedContainer.style.position = 'relative';
                            clonedContainer.style.left = '0';
                            clonedContainer.style.top = '0';
                        }}
                    }}
                }});

                // Update progress
                showProgress(`正在保存${{formatName}}图片...`, '即将完成...');

                // Convert canvas to blob
                const blob = await new Promise(resolve => {{
                    if (format === 'png') {{
                        canvas.toBlob(resolve, 'image/png', 1.0);
                    }} else {{
                        canvas.toBlob(resolve, 'image/jpeg', 0.95);
                    }}
                }});

                // Create download link
                const url = URL.createObjectURL(blob);
                const link = document.createElement('a');
                const timestamp = new Date().toISOString().slice(0,19).replace(/:/g,'-');
                link.download = `xQuantify_Trading_Report_${{timestamp}}.${{format}}`;
                link.href = url;

                // Trigger download
                document.body.appendChild(link);
                link.click();
                document.body.removeChild(link);

                // Cleanup
                URL.revokeObjectURL(url);

                // Hide progress after a short delay
                setTimeout(() => {{
                    hideProgress();
                }}, 500);

            }} catch (error) {{
                console.error('Image generation error:', error);
                hideProgress();
                throw error;
            }}
        }}

        // Keyboard shortcuts
        document.addEventListener('keydown', function(e) {{
            // Ctrl+P or Cmd+P for PDF
            if ((e.ctrlKey || e.metaKey) && e.key === 'p') {{
                e.preventDefault();
                downloadReport('pdf');
            }}
            // Ctrl+Shift+I or Cmd+Shift+I for PNG
            if ((e.ctrlKey || e.metaKey) && e.shiftKey && e.key === 'I') {{
                e.preventDefault();
                downloadReport('png');
            }}
        }});
    </script>
</body>
</html>
        """

        return html


# ===== 主程序入口 =====
def main():
    """主函数"""
    # 设置控制台编码为UTF-8
    import sys
    if sys.platform == 'win32':
        try:
            import io
            sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
        except:
            pass

    print("""
╔═══════════════════════════════════════════════════════════════════════╗
║                                                                       ║
║                    📈 xQuantify Trading Analyzer 📈                   ║
║                                                                       ║
║              Professional Quantitative Trading Analytics             ║
║                    专业量化交易分析  ·  数据驱动决策                   ║
║                                                                       ║
╚═══════════════════════════════════════════════════════════════════════╝
    """)

    # 创建分析器实例
    analyzer = TradingAnalyzer(ANALYSIS_CONFIG)

    # 运行完整分析
    results = analyzer.run_full_analysis()

    if results:
        print("\n✅ 分析报告已生成！请查看 HTML 文件获取详细可视化报告。")
    else:
        print("\n❌ 分析失败！请检查MT5连接和配置。")


if __name__ == "__main__":
    main()
