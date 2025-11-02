# -*- coding: utf-8 -*-
"""
MarketScanner.py - 智能市场环境感知器 (Scalping专用版)
适用于1-5分钟短线交易的独立市场分析模块
可被其他程序调用，提供明确的交易方向和信号强度
修复版本 - 解决 TA-Lib 数据类型问题
"""

import MetaTrader5 as mt5
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
import json
import time
from typing import Dict, List, Tuple, Optional
from enum import Enum
import talib
import warnings
warnings.filterwarnings('ignore')

# ==================== 枚举和配置 ====================

class SignalStrength(Enum):
    """信号强度"""
    STRONG_BUY = 2      # 强烈买入
    BUY = 1             # 买入
    NEUTRAL = 0         # 中性
    SELL = -1           # 卖出
    STRONG_SELL = -2    # 强烈卖出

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

class MarketTrend(Enum):
    """市场趋势"""
    STRONG_UPTREND = "强势上涨"
    UPTREND = "上涨"
    SIDEWAYS = "震荡"
    DOWNTREND = "下跌"
    STRONG_DOWNTREND = "强势下跌"

class ScalpingConfig:
    """Scalping配置参数"""
    def __init__(self):
        # 时间框架设置
        self.primary_timeframe = mt5.TIMEFRAME_M5      # 主要时间框架
        self.secondary_timeframe = mt5.TIMEFRAME_M1    # 辅助时间框架
        self.trend_timeframe = mt5.TIMEFRAME_M15       # 趋势确认框架
        
        # 数据长度
        self.bars_count = 100                          # 获取K线数量
        
        # 技术指标参数
        self.rsi_period = 14                           # RSI周期
        self.rsi_oversold = 30                         # RSI超卖
        self.rsi_overbought = 70                       # RSI超买
        
        self.ema_fast = 8                              # 快速EMA
        self.ema_slow = 21                             # 慢速EMA
        self.ema_trend = 50                            # 趋势EMA
        
        self.bb_period = 20                            # 布林带周期
        self.bb_std = 2.0                              # 布林带标准差
        
        self.atr_period = 14                           # ATR周期
        self.volume_ma = 20                            # 成交量均线
        
        self.stoch_k = 5                               # 随机指标K值
        self.stoch_d = 3                               # 随机指标D值
        self.stoch_smooth = 3                          # 随机指标平滑
        
        # 信号阈值
        self.trend_strength_threshold = 0.0003         # 趋势强度阈值
        self.volume_multiplier = 1.5                   # 成交量倍数
        self.atr_multiplier = 1.0                      # ATR倍数
        
        # Scalping特定参数
        self.min_pip_movement = 5                      # 最小点数变动
        self.max_spread = 3                            # 最大点差
        self.signal_expiry_seconds = 60                # 信号有效期(秒)

# ==================== 主要分析类 ====================

class MarketScanner:
    """市场扫描器主类"""
    
    def __init__(self, symbol: str = "XAUUSD+", config: ScalpingConfig = None):
        """
        初始化市场扫描器
        
        Args:
            symbol: 交易品种
            config: 配置对象
        """
        self.symbol = symbol
        self.config = config or ScalpingConfig()
        self.last_signal_time = None
        self.signal_history = []
        self.is_initialized = False
        
        # 缓存数据
        self.cache = {
            'last_update': None,
            'data': None,
            'indicators': None
        }
        
        # 初始化MT5
        self._init_mt5()
    
    def _init_mt5(self):
        """初始化MT5连接"""
        if not mt5.initialize():
            raise Exception("MT5初始化失败")
        
        # 确保品种可用
        if not mt5.symbol_select(self.symbol, True):
            raise Exception(f"无法选择品种: {self.symbol}")
        
        self.symbol_info = mt5.symbol_info(self.symbol)
        if self.symbol_info is None:
            raise Exception(f"无法获取品种信息: {self.symbol}")
        
        self.is_initialized = True
        print(f"[{datetime.now().strftime('%H:%M:%S')}] MarketScanner初始化成功: {self.symbol}")
    
    def _get_market_data(self, timeframe: int, bars: int = None) -> pd.DataFrame:
        """获取市场数据"""
        if bars is None:
            bars = self.config.bars_count
        
        rates = mt5.copy_rates_from_pos(self.symbol, timeframe, 0, bars)
        if rates is None or len(rates) == 0:
            return None
        
        df = pd.DataFrame(rates)
        df['time'] = pd.to_datetime(df['time'], unit='s')
        
        # 确保数值列为 float64 类型
        numeric_columns = ['open', 'high', 'low', 'close', 'tick_volume']
        if 'real_volume' in df.columns:
            numeric_columns.append('real_volume')
        
        for col in numeric_columns:
            if col in df.columns:
                df[col] = df[col].astype(np.float64)
        
        return df
    
    def _safe_array_convert(self, data) -> np.ndarray:
        """安全地将数据转换为 TA-Lib 兼容的数组"""
        # 转换为 numpy 数组并确保是 float64 类型
        arr = np.asarray(data, dtype=np.float64)
        
        # 检查并处理 NaN 和无穷大值
        if np.any(np.isnan(arr)) or np.any(np.isinf(arr)):
            # 用前一个有效值填充 NaN
            mask = np.isfinite(arr)
            if np.any(mask):
                # 如果有有效值，用最近的有效值填充
                arr = pd.Series(arr).fillna(method='ffill').fillna(method='bfill').values
            else:
                # 如果全是 NaN，用 0 填充
                arr = np.zeros_like(arr)
        
        return arr
    
    def _calculate_indicators(self, df: pd.DataFrame) -> Dict:
        """计算技术指标"""
        indicators = {}
        
        try:
            # 安全地获取价格数据
            close = self._safe_array_convert(df['close'].values)
            high = self._safe_array_convert(df['high'].values)
            low = self._safe_array_convert(df['low'].values)
            
            # 获取成交量数据
            if 'real_volume' in df.columns and df['real_volume'].sum() > 0:
                volume = self._safe_array_convert(df['real_volume'].values)
            else:
                volume = self._safe_array_convert(df['tick_volume'].values)
            
            # 检查数据长度
            min_length = min(len(close), len(high), len(low), len(volume))
            if min_length < max(self.config.ema_trend, self.config.bb_period, self.config.atr_period):
                print(f"警告: 数据长度不足 ({min_length}), 某些指标可能不准确")
            
            # 移动平均线
            try:
                indicators['ema_fast'] = talib.EMA(close, timeperiod=self.config.ema_fast)
                indicators['ema_slow'] = talib.EMA(close, timeperiod=self.config.ema_slow)
                indicators['ema_trend'] = talib.EMA(close, timeperiod=self.config.ema_trend)
            except Exception as e:
                print(f"EMA计算错误: {e}")
                # 使用简单移动平均作为备选
                indicators['ema_fast'] = talib.SMA(close, timeperiod=self.config.ema_fast)
                indicators['ema_slow'] = talib.SMA(close, timeperiod=self.config.ema_slow)
                indicators['ema_trend'] = talib.SMA(close, timeperiod=self.config.ema_trend)
            
            # RSI
            try:
                indicators['rsi'] = talib.RSI(close, timeperiod=self.config.rsi_period)
            except Exception as e:
                print(f"RSI计算错误: {e}")
                indicators['rsi'] = np.full_like(close, 50.0)  # 默认值
            
            # 布林带
            try:
                upper, middle, lower = talib.BBANDS(
                    close, 
                    timeperiod=self.config.bb_period,
                    nbdevup=self.config.bb_std,
                    nbdevdn=self.config.bb_std
                )
                indicators['bb_upper'] = upper
                indicators['bb_middle'] = middle
                indicators['bb_lower'] = lower
                indicators['bb_width'] = upper - lower
                
                # 避免除零错误
                bb_range = upper - lower
                bb_range = np.where(bb_range < 1e-10, 1e-10, bb_range)
                indicators['bb_position'] = (close - lower) / bb_range
            except Exception as e:
                print(f"布林带计算错误: {e}")
                indicators['bb_upper'] = close * 1.02
                indicators['bb_middle'] = close
                indicators['bb_lower'] = close * 0.98
                indicators['bb_width'] = close * 0.04
                indicators['bb_position'] = np.full_like(close, 0.5)
            
            # 随机指标
            try:
                slowk, slowd = talib.STOCH(
                    high, low, close,
                    fastk_period=self.config.stoch_k,
                    slowk_period=self.config.stoch_smooth,
                    slowk_matype=0,
                    slowd_period=self.config.stoch_d,
                    slowd_matype=0
                )
                indicators['stoch_k'] = slowk
                indicators['stoch_d'] = slowd
            except Exception as e:
                print(f"随机指标计算错误: {e}")
                indicators['stoch_k'] = np.full_like(close, 50.0)
                indicators['stoch_d'] = np.full_like(close, 50.0)
            
            # ATR和波动率
            try:
                indicators['atr'] = talib.ATR(high, low, close, timeperiod=self.config.atr_period)
            except Exception as e:
                print(f"ATR计算错误: {e}")
                # 简单的价格范围作为ATR替代
                indicators['atr'] = (high - low)
            
            # MACD
            try:
                macd, signal, hist = talib.MACD(close, fastperiod=12, slowperiod=26, signalperiod=9)
                indicators['macd'] = macd
                indicators['macd_signal'] = signal
                indicators['macd_hist'] = hist
            except Exception as e:
                print(f"MACD计算错误: {e}")
                indicators['macd'] = np.zeros_like(close)
                indicators['macd_signal'] = np.zeros_like(close)
                indicators['macd_hist'] = np.zeros_like(close)
            
            # 成交量指标
            try:
                indicators['volume_ma'] = talib.SMA(volume, timeperiod=self.config.volume_ma)
                volume_ma = indicators['volume_ma']
                volume_ma = np.where(volume_ma < 1e-10, 1e-10, volume_ma)  # 避免除零
                indicators['volume_ratio'] = volume / volume_ma
            except Exception as e:
                print(f"成交量指标计算错误: {e}")
                indicators['volume_ma'] = volume
                indicators['volume_ratio'] = np.ones_like(volume)
            
            # 动量指标
            try:
                indicators['momentum'] = talib.MOM(close, timeperiod=10)
                indicators['roc'] = talib.ROC(close, timeperiod=10)
            except Exception as e:
                print(f"动量指标计算错误: {e}")
                indicators['momentum'] = np.zeros_like(close)
                indicators['roc'] = np.zeros_like(close)
            
            # 价格行为
            try:
                indicators['price_change'] = np.diff(close, prepend=close[0])
                close_safe = np.where(close < 1e-10, 1e-10, close)  # 避免除零
                indicators['price_change_pct'] = indicators['price_change'] / close_safe * 100
            except Exception as e:
                print(f"价格行为计算错误: {e}")
                indicators['price_change'] = np.zeros_like(close)
                indicators['price_change_pct'] = np.zeros_like(close)
            
            return indicators
            
        except Exception as e:
            print(f"指标计算总体错误: {e}")
            # 返回默认值
            length = len(df)
            return {
                'ema_fast': np.full(length, df['close'].iloc[-1]),
                'ema_slow': np.full(length, df['close'].iloc[-1]),
                'ema_trend': np.full(length, df['close'].iloc[-1]),
                'rsi': np.full(length, 50.0),
                'bb_upper': np.full(length, df['close'].iloc[-1] * 1.02),
                'bb_middle': np.full(length, df['close'].iloc[-1]),
                'bb_lower': np.full(length, df['close'].iloc[-1] * 0.98),
                'bb_width': np.full(length, df['close'].iloc[-1] * 0.04),
                'bb_position': np.full(length, 0.5),
                'stoch_k': np.full(length, 50.0),
                'stoch_d': np.full(length, 50.0),
                'atr': np.full(length, abs(df['high'].iloc[-1] - df['low'].iloc[-1])),
                'macd': np.zeros(length),
                'macd_signal': np.zeros(length),
                'macd_hist': np.zeros(length),
                'volume_ma': df['tick_volume'].values,
                'volume_ratio': np.ones(length),
                'momentum': np.zeros(length),
                'roc': np.zeros(length),
                'price_change': np.zeros(length),
                'price_change_pct': np.zeros(length)
            }
    
    def _safe_get_last_value(self, array, default=0):
        """安全地获取数组的最后一个有效值"""
        if array is None or len(array) == 0:
            return default
        
        # 从后往前找第一个有限值
        for i in range(len(array) - 1, -1, -1):
            if np.isfinite(array[i]):
                return array[i]
        
        return default
    
    def _analyze_trend(self, df: pd.DataFrame, indicators: Dict) -> Tuple[MarketTrend, float]:
        """分析市场趋势"""
        close = df['close'].values
        
        # 安全地获取EMA值
        ema_fast = self._safe_get_last_value(indicators['ema_fast'], close[-1])
        ema_slow = self._safe_get_last_value(indicators['ema_slow'], close[-1])
        ema_trend = self._safe_get_last_value(indicators['ema_trend'], close[-1])
        current_price = close[-1]
        
        # 趋势得分 (-100 到 +100)
        trend_score = 0
        
        # EMA排列 (40分)
        if ema_fast > ema_slow > ema_trend:
            trend_score += 40  # 多头排列
        elif ema_fast < ema_slow < ema_trend:
            trend_score -= 40  # 空头排列
        else:
            trend_score += 0   # 混乱排列
        
        # 价格位置 (20分)
        if current_price > ema_trend:
            trend_score += 20
        else:
            trend_score -= 20
        
        # MACD (20分)
        macd_hist = self._safe_get_last_value(indicators['macd_hist'], 0)
        if macd_hist > 0:
            trend_score += min(20, abs(macd_hist) * 1000)
        else:
            trend_score -= min(20, abs(macd_hist) * 1000)
        
        # 动量 (20分)
        momentum = self._safe_get_last_value(indicators['momentum'], 0)
        trend_score += np.clip(momentum * 100, -20, 20)
        
        # 确定趋势类型
        if trend_score >= 60:
            trend = MarketTrend.STRONG_UPTREND
        elif trend_score >= 20:
            trend = MarketTrend.UPTREND
        elif trend_score <= -60:
            trend = MarketTrend.STRONG_DOWNTREND
        elif trend_score <= -20:
            trend = MarketTrend.DOWNTREND
        else:
            trend = MarketTrend.SIDEWAYS
        
        # 趋势强度 (0-1)
        trend_strength = abs(trend_score) / 100.0
        
        return trend, trend_strength
    
    def _calculate_win_probability(self, signal_score: int, trend: MarketTrend,
                                   trend_strength: float, indicators: Dict,
                                   signal_direction: int) -> Tuple[float, List[str]]:
        """
        Calculate win probability based on multiple factors
        Returns: (probability%, contributing_factors)
        """
        base_probability = 50.0  # Start at neutral
        factors = []

        # Factor 1: Signal Strength (max ±15%)
        signal_contribution = min(15, abs(signal_score) * 2)
        if signal_score > 0 and signal_direction > 0:  # Buy signal
            base_probability += signal_contribution
            factors.append(f"Signal Strength: +{signal_contribution:.1f}%")
        elif signal_score < 0 and signal_direction < 0:  # Sell signal
            base_probability += signal_contribution
            factors.append(f"Signal Strength: +{signal_contribution:.1f}%")

        # Factor 2: Trend Alignment (max ±20%)
        trend_value = 0
        if trend in [MarketTrend.STRONG_UPTREND, MarketTrend.UPTREND] and signal_direction > 0:
            trend_value = 15 + (5 if trend == MarketTrend.STRONG_UPTREND else 0)
            factors.append(f"Trend Alignment: +{trend_value:.1f}%")
        elif trend in [MarketTrend.STRONG_DOWNTREND, MarketTrend.DOWNTREND] and signal_direction < 0:
            trend_value = 15 + (5 if trend == MarketTrend.STRONG_DOWNTREND else 0)
            factors.append(f"Trend Alignment: +{trend_value:.1f}%")
        elif trend == MarketTrend.SIDEWAYS:
            trend_value = -10
            factors.append(f"Sideways Market: {trend_value:.1f}%")
        else:
            trend_value = -15  # Counter-trend
            factors.append(f"Counter-Trend: {trend_value:.1f}%")
        base_probability += trend_value

        # Factor 3: RSI Conditions (max ±10%)
        rsi = self._safe_get_last_value(indicators.get('rsi'), 50)
        rsi_contribution = 0
        if signal_direction > 0:  # Buy signal
            if rsi < 30:
                rsi_contribution = 10
                factors.append(f"RSI Oversold: +{rsi_contribution:.1f}%")
            elif rsi < 40:
                rsi_contribution = 5
                factors.append(f"RSI Low: +{rsi_contribution:.1f}%")
            elif rsi > 70:
                rsi_contribution = -8
                factors.append(f"RSI Overbought: {rsi_contribution:.1f}%")
        else:  # Sell signal
            if rsi > 70:
                rsi_contribution = 10
                factors.append(f"RSI Overbought: +{rsi_contribution:.1f}%")
            elif rsi > 60:
                rsi_contribution = 5
                factors.append(f"RSI High: +{rsi_contribution:.1f}%")
            elif rsi < 30:
                rsi_contribution = -8
                factors.append(f"RSI Oversold: {rsi_contribution:.1f}%")
        base_probability += rsi_contribution

        # Factor 4: Volatility (max ±8%)
        atr = self._safe_get_last_value(indicators.get('atr'), 0.001)
        atr_ma = np.nanmean(indicators.get('atr', [atr])[-20:])
        if atr > atr_ma * 1.5:
            volatility_factor = -5
            factors.append(f"High Volatility: {volatility_factor:.1f}%")
            base_probability += volatility_factor
        elif atr < atr_ma * 0.7:
            volatility_factor = 3
            factors.append(f"Low Volatility: +{volatility_factor:.1f}%")
            base_probability += volatility_factor

        # Factor 5: Volume Confirmation (max ±7%)
        volume_ratio = self._safe_get_last_value(indicators.get('volume_ratio'), 1.0)
        if volume_ratio > 1.5:
            volume_factor = 7
            factors.append(f"Volume Surge: +{volume_factor:.1f}%")
            base_probability += volume_factor
        elif volume_ratio < 0.7:
            volume_factor = -5
            factors.append(f"Low Volume: {volume_factor:.1f}%")
            base_probability += volume_factor

        # Factor 6: MACD Alignment (max ±8%)
        macd_hist = self._safe_get_last_value(indicators.get('macd_hist'), 0)
        if (macd_hist > 0 and signal_direction > 0) or (macd_hist < 0 and signal_direction < 0):
            macd_factor = 8
            factors.append(f"MACD Aligned: +{macd_factor:.1f}%")
            base_probability += macd_factor

        # Factor 7: Stochastic Confirmation (max ±7%)
        stoch_k = self._safe_get_last_value(indicators.get('stoch_k'), 50)
        stoch_d = self._safe_get_last_value(indicators.get('stoch_d'), 50)
        if signal_direction > 0 and stoch_k < 20 and stoch_k > stoch_d:
            stoch_factor = 7
            factors.append(f"Stoch Bullish: +{stoch_factor:.1f}%")
            base_probability += stoch_factor
        elif signal_direction < 0 and stoch_k > 80 and stoch_k < stoch_d:
            stoch_factor = 7
            factors.append(f"Stoch Bearish: +{stoch_factor:.1f}%")
            base_probability += stoch_factor

        # Clamp to reasonable range
        final_probability = max(25, min(90, base_probability))

        return final_probability, factors

    def _generate_scalping_signal(self, df: pd.DataFrame, indicators: Dict,
                                  trend: MarketTrend, trend_strength: float) -> Dict:
        """生成Scalping交易信号"""

        signal = {
            'time': datetime.now().isoformat(),
            'symbol': self.symbol,
            'direction': SignalStrength.NEUTRAL,
            'strength': 0,
            'entry_price': 0,
            'stop_loss': 0,
            'take_profit': 0,
            'reasons': [],
            'risk_level': 'MEDIUM',
            'confidence': 0,
            'win_probability': 0,
            'win_factors': [],
            'risk_reward_ratio': 0
        }
        
        close = df['close'].values
        current_price = close[-1]
        
        # 安全地获取最新指标值
        rsi = self._safe_get_last_value(indicators['rsi'], 50)
        stoch_k = self._safe_get_last_value(indicators['stoch_k'], 50)
        stoch_d = self._safe_get_last_value(indicators['stoch_d'], 50)
        bb_position = self._safe_get_last_value(indicators['bb_position'], 0.5)
        volume_ratio = self._safe_get_last_value(indicators['volume_ratio'], 1.0)
        atr = self._safe_get_last_value(indicators['atr'], abs(current_price * 0.001))
        
        buy_signals = 0
        sell_signals = 0
        
        # ========== 买入信号判断 ==========
        
        # RSI超卖反弹
        if rsi < self.config.rsi_oversold:
            buy_signals += 2
            signal['reasons'].append(f"RSI超卖({rsi:.1f})")
        elif rsi < 40:
            buy_signals += 1
        
        # 随机指标超卖
        if stoch_k < 20 and stoch_d < 20 and stoch_k > stoch_d:
            buy_signals += 2
            signal['reasons'].append("Stoch超卖金叉")
        
        # 布林带下轨反弹
        if bb_position < 0.2:
            buy_signals += 1
            signal['reasons'].append("触及布林带下轨")
        
        # 上升趋势回调
        if trend in [MarketTrend.UPTREND, MarketTrend.STRONG_UPTREND]:
            if rsi < 50:  # 趋势中的回调
                buy_signals += 2
                signal['reasons'].append("上升趋势回调")
        
        # EMA支撑
        ema_fast = self._safe_get_last_value(indicators['ema_fast'], current_price)
        if abs(current_price - ema_fast) / max(ema_fast, 1e-10) < 0.001:  # 接近快速EMA
            buy_signals += 1
            signal['reasons'].append("EMA支撑")
        
        # ========== 卖出信号判断 ==========
        
        # RSI超买
        if rsi > self.config.rsi_overbought:
            sell_signals += 2
            signal['reasons'].append(f"RSI超买({rsi:.1f})")
        elif rsi > 60:
            sell_signals += 1
        
        # 随机指标超买
        if stoch_k > 80 and stoch_d > 80 and stoch_k < stoch_d:
            sell_signals += 2
            signal['reasons'].append("Stoch超买死叉")
        
        # 布林带上轨压力
        if bb_position > 0.8:
            sell_signals += 1
            signal['reasons'].append("触及布林带上轨")
        
        # 下降趋势反弹
        if trend in [MarketTrend.DOWNTREND, MarketTrend.STRONG_DOWNTREND]:
            if rsi > 50:  # 趋势中的反弹
                sell_signals += 2
                signal['reasons'].append("下降趋势反弹")
        
        # ========== 成交量确认 ==========
        if volume_ratio > self.config.volume_multiplier:
            if buy_signals > sell_signals:
                buy_signals += 1
                signal['reasons'].append("放量确认")
            elif sell_signals > buy_signals:
                sell_signals += 1
                signal['reasons'].append("放量确认")
        
        # ========== 确定最终信号 ==========
        net_signal = buy_signals - sell_signals
        
        if net_signal >= 4:
            signal['direction'] = SignalStrength.STRONG_BUY
            signal['strength'] = min(100, net_signal * 20)
        elif net_signal >= 2:
            signal['direction'] = SignalStrength.BUY
            signal['strength'] = min(80, net_signal * 20)
        elif net_signal <= -4:
            signal['direction'] = SignalStrength.STRONG_SELL
            signal['strength'] = min(100, abs(net_signal) * 20)
        elif net_signal <= -2:
            signal['direction'] = SignalStrength.SELL
            signal['strength'] = min(80, abs(net_signal) * 20)
        else:
            signal['direction'] = SignalStrength.NEUTRAL
            signal['strength'] = 0
        
        # 设置入场价格和止损止盈
        if signal['direction'] in [SignalStrength.BUY, SignalStrength.STRONG_BUY]:
            signal['entry_price'] = current_price
            signal['stop_loss'] = current_price - (atr * 1.5)
            signal['take_profit'] = current_price + (atr * 2.0)
            signal['confidence'] = min(90, 50 + trend_strength * 30 + signal['strength'] / 5)

            # Calculate win probability
            win_prob, win_factors = self._calculate_win_probability(
                buy_signals - sell_signals, trend, trend_strength, indicators, 1
            )
            signal['win_probability'] = win_prob
            signal['win_factors'] = win_factors

            # Calculate risk-reward ratio
            risk = abs(signal['entry_price'] - signal['stop_loss'])
            reward = abs(signal['take_profit'] - signal['entry_price'])
            signal['risk_reward_ratio'] = round(reward / risk if risk > 0 else 0, 2)

        elif signal['direction'] in [SignalStrength.SELL, SignalStrength.STRONG_SELL]:
            signal['entry_price'] = current_price
            signal['stop_loss'] = current_price + (atr * 1.5)
            signal['take_profit'] = current_price - (atr * 2.0)
            signal['confidence'] = min(90, 50 + trend_strength * 30 + signal['strength'] / 5)

            # Calculate win probability
            win_prob, win_factors = self._calculate_win_probability(
                buy_signals - sell_signals, trend, trend_strength, indicators, -1
            )
            signal['win_probability'] = win_prob
            signal['win_factors'] = win_factors

            # Calculate risk-reward ratio
            risk = abs(signal['stop_loss'] - signal['entry_price'])
            reward = abs(signal['entry_price'] - signal['take_profit'])
            signal['risk_reward_ratio'] = round(reward / risk if risk > 0 else 0, 2)
        
        # 风险评估
        if trend == MarketTrend.SIDEWAYS:
            signal['risk_level'] = 'HIGH'
        elif signal['direction'].value * (1 if trend in [MarketTrend.UPTREND, MarketTrend.STRONG_UPTREND] else -1) > 0:
            signal['risk_level'] = 'LOW'
        else:
            signal['risk_level'] = 'MEDIUM'
        
        return signal
    
    def _check_spread(self) -> bool:
        """检查点差是否适合交易"""
        try:
            tick = mt5.symbol_info_tick(self.symbol)
            if tick is None:
                return False
            
            spread = (tick.ask - tick.bid) / self.symbol_info.point
            return spread <= self.config.max_spread
        except Exception as e:
            print(f"检查点差时出错: {e}")
            return True  # 默认允许交易
    
    def scan(self, use_cache: bool = True, cache_seconds: int = 5) -> Dict:
        """
        执行市场扫描
        
        Args:
            use_cache: 是否使用缓存
            cache_seconds: 缓存有效期(秒)
        
        Returns:
            包含分析结果的字典
        """
        # 检查缓存
        if use_cache and self.cache['last_update']:
            if (datetime.now() - self.cache['last_update']).seconds < cache_seconds:
                return self.cache['data']
        
        try:
            # 获取多时间框架数据
            df_main = self._get_market_data(self.config.primary_timeframe)
            df_trend = self._get_market_data(self.config.trend_timeframe)
            
            if df_main is None or df_trend is None:
                return {'error': '无法获取市场数据'}
            
            if len(df_main) < 50 or len(df_trend) < 50:
                return {'error': '数据长度不足'}
            
            # 计算指标
            indicators_main = self._calculate_indicators(df_main)
            indicators_trend = self._calculate_indicators(df_trend)
            
            # 分析趋势
            trend, trend_strength = self._analyze_trend(df_trend, indicators_trend)
            
            # 生成交易信号
            signal = self._generate_scalping_signal(df_main, indicators_main, trend, trend_strength)
            
            # 检查点差
            spread_ok = self._check_spread()
            if not spread_ok:
                signal['direction'] = SignalStrength.NEUTRAL
                signal['reasons'].append("点差过大")
            
            # 构建返回结果
            result = {
                'timestamp': datetime.now().isoformat(),
                'symbol': self.symbol,
                'trend': {
                    'direction': trend.value,
                    'strength': round(trend_strength, 2)
                },
                'signal': {
                    'direction': signal['direction'].name,
                    'direction_value': signal['direction'].value,
                    'strength': signal['strength'],
                    'confidence': signal['confidence'],
                    'entry_price': round(signal['entry_price'], self.symbol_info.digits),
                    'stop_loss': round(signal['stop_loss'], self.symbol_info.digits),
                    'take_profit': round(signal['take_profit'], self.symbol_info.digits),
                    'risk_level': signal['risk_level'],
                    'reasons': signal['reasons'],
                    'win_probability': round(signal['win_probability'], 1),
                    'win_factors': signal['win_factors'],
                    'risk_reward_ratio': signal['risk_reward_ratio']
                },
                'indicators': {
                    'rsi': round(self._safe_get_last_value(indicators_main['rsi'], 50), 2),
                    'stoch_k': round(self._safe_get_last_value(indicators_main['stoch_k'], 50), 2),
                    'stoch_d': round(self._safe_get_last_value(indicators_main['stoch_d'], 50), 2),
                    'bb_position': round(self._safe_get_last_value(indicators_main['bb_position'], 0.5), 2),
                    'atr': round(self._safe_get_last_value(indicators_main['atr'], 0.001), self.symbol_info.digits),
                    'volume_ratio': round(self._safe_get_last_value(indicators_main['volume_ratio'], 1.0), 2)
                },
                'market_conditions': {
                    'spread_ok': spread_ok,
                    'volatility': 'HIGH' if self._safe_get_last_value(indicators_main['atr'], 0) > np.nanmean(indicators_main['atr'][-20:]) * 1.5 else 'NORMAL'
                }
            }
            
            # 更新缓存
            self.cache['last_update'] = datetime.now()
            self.cache['data'] = result
            
            # 记录信号历史
            if signal['direction'] != SignalStrength.NEUTRAL:
                self.signal_history.append({
                    'time': datetime.now(),
                    'signal': signal['direction'].name,
                    'price': signal['entry_price']
                })
                # 只保留最近20个信号
                self.signal_history = self.signal_history[-20:]
            
            return result
            
        except Exception as e:
            print(f"扫描过程中出错: {e}")
            return {'error': str(e)}
    
    def get_quick_signal(self) -> str:
        """获取快速信号（简化版）"""
        result = self.scan()
        if 'error' in result:
            return "ERROR"
        
        direction = result['signal']['direction_value']
        if direction == 2:
            return "STRONG_BUY"
        elif direction == 1:
            return "BUY"
        elif direction == -1:
            return "SELL"
        elif direction == -2:
            return "STRONG_SELL"
        else:
            return "WAIT"
    
    def close(self):
        """关闭连接"""
        if self.is_initialized:
            mt5.shutdown()
            self.is_initialized = False

# ==================== 专业输出格式化 ====================

def print_professional_signal(result: Dict):
    """
    Print professional trading signal with colors and formatting
    """
    if 'error' in result:
        print(f"{Colors.RED}ERROR: {result['error']}{Colors.RESET}")
        return

    # Header
    print(f"\n{Colors.BOLD}{Colors.CYAN}{'=' * 80}{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.WHITE}  TRADESENTRY MARKET SCANNER - Professional Trading Signal{Colors.RESET}")
    print(f"{Colors.CYAN}{'=' * 80}{Colors.RESET}\n")

    # Symbol and Time
    print(f"{Colors.BOLD}Symbol:{Colors.RESET} {result['symbol']}")
    print(f"{Colors.BOLD}Time:{Colors.RESET}   {result['timestamp']}")
    print(f"{Colors.GRAY}{'-' * 80}{Colors.RESET}\n")

    # Market Trend
    trend = result['trend']
    trend_color = Colors.GREEN if '上涨' in trend['direction'] else (Colors.RED if '下跌' in trend['direction'] else Colors.YELLOW)
    print(f"{Colors.BOLD}MARKET TREND:{Colors.RESET}")
    print(f"  Direction: {trend_color}{trend['direction']}{Colors.RESET}")
    print(f"  Strength:  {Colors.CYAN}{trend['strength'] * 100:.0f}%{Colors.RESET}")
    print()

    # Trading Signal
    signal = result['signal']
    signal_dir = signal['direction']

    if signal_dir in ['BUY', 'STRONG_BUY']:
        action_color = Colors.GREEN
        action_icon = "↑"
        action_text = "BUY" if signal_dir == 'BUY' else "STRONG BUY"
    elif signal_dir in ['SELL', 'STRONG_SELL']:
        action_color = Colors.RED
        action_icon = "↓"
        action_text = "SELL" if signal_dir == 'SELL' else "STRONG SELL"
    else:
        action_color = Colors.YELLOW
        action_icon = "⊙"
        action_text = "WAIT / NO SIGNAL"

    print(f"{Colors.BOLD}{Colors.UNDERLINE}TRADING SIGNAL:{Colors.RESET}")
    print(f"  {Colors.BOLD}Action:{Colors.RESET} {action_color}{Colors.BOLD}{action_icon} {action_text} {action_icon}{Colors.RESET}")
    print()

    if signal['direction_value'] != 0:
        # Win Probability (main highlight)
        win_prob = signal['win_probability']
        prob_color = Colors.GREEN if win_prob >= 70 else (Colors.YELLOW if win_prob >= 55 else Colors.RED)
        prob_bar = "█" * int(win_prob / 5) + "░" * (20 - int(win_prob / 5))

        print(f"{Colors.BOLD}WIN PROBABILITY:{Colors.RESET}")
        print(f"  {prob_color}{Colors.BOLD}{win_prob:.1f}%{Colors.RESET} [{prob_color}{prob_bar}{Colors.RESET}]")
        print()

        # Trade Parameters
        print(f"{Colors.BOLD}TRADE PARAMETERS:{Colors.RESET}")
        print(f"  Entry Price:  {Colors.WHITE}{signal['entry_price']}{Colors.RESET}")
        print(f"  Stop Loss:    {Colors.RED}{signal['stop_loss']}{Colors.RESET}")
        print(f"  Take Profit:  {Colors.GREEN}{signal['take_profit']}{Colors.RESET}")

        # Risk/Reward
        rr_ratio = signal['risk_reward_ratio']
        rr_color = Colors.GREEN if rr_ratio >= 2.0 else (Colors.YELLOW if rr_ratio >= 1.5 else Colors.RED)
        print(f"  Risk/Reward:  {rr_color}{rr_ratio}:1{Colors.RESET}")

        # Risk Level
        risk_level = signal['risk_level']
        risk_color = Colors.GREEN if risk_level == 'LOW' else (Colors.YELLOW if risk_level == 'MEDIUM' else Colors.RED)
        print(f"  Risk Level:   {risk_color}{risk_level}{Colors.RESET}")
        print()

        # Signal Reasoning
        print(f"{Colors.BOLD}ANALYSIS REASONING:{Colors.RESET}")
        for i, reason in enumerate(signal['reasons'], 1):
            print(f"  {Colors.CYAN}•{Colors.RESET} {reason}")
        print()

        # Win Probability Factors
        print(f"{Colors.BOLD}WIN PROBABILITY BREAKDOWN:{Colors.RESET}")
        for factor in signal['win_factors']:
            if '+' in factor:
                factor_color = Colors.GREEN
            elif '-' in factor:
                factor_color = Colors.RED
            else:
                factor_color = Colors.YELLOW
            print(f"  {factor_color}• {factor}{Colors.RESET}")
        print()

        # Technical Indicators
        print(f"{Colors.BOLD}KEY INDICATORS:{Colors.RESET}")
        indicators = result['indicators']

        # RSI
        rsi = indicators['rsi']
        rsi_color = Colors.GREEN if rsi < 40 else (Colors.RED if rsi > 60 else Colors.YELLOW)
        rsi_status = "Oversold" if rsi < 30 else ("Overbought" if rsi > 70 else "Neutral")
        print(f"  RSI(14):      {rsi_color}{rsi:.1f}{Colors.RESET} - {rsi_status}")

        # Stochastic
        stoch_k = indicators['stoch_k']
        stoch_d = indicators['stoch_d']
        print(f"  Stochastic:   K={stoch_k:.1f}, D={stoch_d:.1f}")

        # ATR
        print(f"  ATR:          {indicators['atr']}")

        # Volume
        vol_ratio = indicators['volume_ratio']
        vol_color = Colors.GREEN if vol_ratio > 1.2 else Colors.YELLOW
        print(f"  Volume Ratio: {vol_color}{vol_ratio:.2f}x{Colors.RESET}")
        print()

        # Market Conditions
        conditions = result['market_conditions']
        print(f"{Colors.BOLD}MARKET CONDITIONS:{Colors.RESET}")
        spread_status = f"{Colors.GREEN}✓ Good{Colors.RESET}" if conditions['spread_ok'] else f"{Colors.RED}✗ Too Wide{Colors.RESET}"
        print(f"  Spread:       {spread_status}")
        vol_status = conditions['volatility']
        vol_color = Colors.RED if vol_status == 'HIGH' else Colors.GREEN
        print(f"  Volatility:   {vol_color}{vol_status}{Colors.RESET}")
        print()

        # Action Recommendation
        print(f"{Colors.BOLD}{Colors.UNDERLINE}RECOMMENDATION:{Colors.RESET}")
        if win_prob >= 65 and rr_ratio >= 1.8 and conditions['spread_ok']:
            rec_color = Colors.GREEN
            rec_text = f"✓ FAVORABLE CONDITIONS - Consider {action_text}"
        elif win_prob >= 55 and rr_ratio >= 1.5:
            rec_color = Colors.YELLOW
            rec_text = f"⚠ MODERATE CONDITIONS - Use caution with {action_text}"
        else:
            rec_color = Colors.RED
            rec_text = "✗ UNFAVORABLE CONDITIONS - Wait for better setup"
        print(f"  {rec_color}{Colors.BOLD}{rec_text}{Colors.RESET}")

    else:
        print(f"{Colors.YELLOW}No strong signal detected. Market conditions not favorable for entry.{Colors.RESET}")
        print(f"\n{Colors.BOLD}Current Indicators:{Colors.RESET}")
        indicators = result['indicators']
        print(f"  RSI: {indicators['rsi']:.1f}")
        print(f"  Stoch: {indicators['stoch_k']:.1f}/{indicators['stoch_d']:.1f}")
        print(f"  ATR: {indicators['atr']}")

    # Footer
    print(f"\n{Colors.CYAN}{'=' * 80}{Colors.RESET}")
    print(f"{Colors.GRAY}Disclaimer: This is automated analysis. Always do your own research.{Colors.RESET}")
    print(f"{Colors.CYAN}{'=' * 80}{Colors.RESET}\n")

# ==================== API接口函数 ====================

def analyze_market(symbol: str = "XAUUSD", output_format: str = "json") -> str:
    """
    供外部程序调用的API接口

    Args:
        symbol: 交易品种
        output_format: 输出格式 (json/simple/professional)

    Returns:
        JSON格式的分析结果或简单信号
    """
    scanner = None
    try:
        scanner = MarketScanner(symbol)

        if output_format == "simple":
            return scanner.get_quick_signal()
        elif output_format == "professional":
            result = scanner.scan()
            print_professional_signal(result)
            return ""
        else:
            result = scanner.scan()
            return json.dumps(result, indent=2, ensure_ascii=False)

    except Exception as e:
        return json.dumps({'error': str(e)})
    finally:
        if scanner:
            scanner.close()

# ==================== 实时监控模式 ====================

def run_realtime_monitor(symbol: str = "XAUUSD", interval: int = 5, mode: str = "professional"):
    """
    实时监控模式

    Args:
        symbol: 交易品种
        interval: 更新间隔(秒)
        mode: 显示模式 (professional/simple)
    """
    print(f"{Colors.BOLD}{Colors.CYAN}启动实时监控: {symbol}{Colors.RESET}")
    print(f"更新间隔: {interval}秒 | 显示模式: {mode}")
    print(f"{Colors.CYAN}{'-' * 80}{Colors.RESET}")

    scanner = MarketScanner(symbol)

    try:
        scan_count = 0
        while True:
            scan_count += 1
            result = scanner.scan(use_cache=False)

            if 'error' in result:
                print(f"{Colors.RED}错误: {result['error']}{Colors.RESET}")
            else:
                if mode == "professional":
                    # Clear screen for better readability (optional)
                    # print("\033[H\033[J")  # Uncomment to clear screen
                    print_professional_signal(result)
                else:
                    # Simple mode - compact output
                    print(f"\n{Colors.GRAY}[{result['timestamp']}] Scan #{scan_count}{Colors.RESET}")
                    print(f"趋势: {result['trend']['direction']} (强度: {result['trend']['strength']})")

                    signal = result['signal']
                    if signal['direction_value'] != 0:
                        action_color = Colors.GREEN if signal['direction_value'] > 0 else Colors.RED
                        print(f"{action_color}信号: {signal['direction']}{Colors.RESET} | 胜率: {Colors.BOLD}{signal['win_probability']:.1f}%{Colors.RESET} | R/R: {signal['risk_reward_ratio']}:1")
                        print(f"   入场: {signal['entry_price']} | SL: {signal['stop_loss']} | TP: {signal['take_profit']}")
                        print(f"   原因: {', '.join(signal['reasons'][:3])}")  # Show first 3 reasons
                    else:
                        print(f"{Colors.YELLOW}⏸️  等待信号...{Colors.RESET}")

            print(f"\n{Colors.GRAY}下次扫描: {interval}秒后... (Ctrl+C 停止){Colors.RESET}")
            time.sleep(interval)

    except KeyboardInterrupt:
        print(f"\n{Colors.YELLOW}停止监控{Colors.RESET}")
    finally:
        scanner.close()

# ==================== 命令行接口 ====================

if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1:
        if sys.argv[1] == "--monitor":
            # 实时监控模式
            symbol = sys.argv[2] if len(sys.argv) > 2 else "XAUUSD"
            interval = int(sys.argv[3]) if len(sys.argv) > 3 else 5
            mode = sys.argv[4] if len(sys.argv) > 4 else "professional"
            run_realtime_monitor(symbol, interval, mode)

        elif sys.argv[1] == "--quick":
            # 快速信号模式
            symbol = sys.argv[2] if len(sys.argv) > 2 else "XAUUSD"
            signal = analyze_market(symbol, "simple")
            print(signal)

        elif sys.argv[1] == "--professional" or sys.argv[1] == "-p":
            # 专业分析模式
            symbol = sys.argv[2] if len(sys.argv) > 2 else "XAUUSD"
            analyze_market(symbol, "professional")

        else:
            # 单次分析模式 (JSON)
            symbol = sys.argv[1]
            result = analyze_market(symbol)
            print(result)
    else:
        # 默认分析 - 使用专业模式
        print(f"{Colors.BOLD}{Colors.CYAN}TradeSentry MarketScanner - 使用方法:{Colors.RESET}\n")
        print(f"  {Colors.GREEN}python MarketScanner.py -p XAUUSD{Colors.RESET}")
        print(f"    专业模式分析 (推荐) - 带胜率、详细原因和彩色输出\n")
        print(f"  {Colors.YELLOW}python MarketScanner.py XAUUSD{Colors.RESET}")
        print(f"    JSON模式分析 - 适合程序调用\n")
        print(f"  {Colors.CYAN}python MarketScanner.py --quick XAUUSD{Colors.RESET}")
        print(f"    快速信号 - 仅返回BUY/SELL/WAIT\n")
        print(f"  {Colors.MAGENTA}python MarketScanner.py --monitor XAUUSD 5 professional{Colors.RESET}")
        print(f"    实时监控 - 每5秒刷新，专业模式显示\n")
        print(f"  {Colors.MAGENTA}python MarketScanner.py --monitor XAUUSD 5 simple{Colors.RESET}")
        print(f"    实时监控 - 每5秒刷新，简洁模式显示\n")
        print(f"{Colors.BOLD}执行默认分析 (专业模式)...{Colors.RESET}\n")
        analyze_market("XAUUSD", "professional")