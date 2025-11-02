# -*- coding: utf-8 -*-
"""
Enhanced TradeSentry.py — 智能交易监控系统 (集成波动率分析和市场状态识别)
- 动态止损：基于ATR和波动率自适应调整止损距离
- 市场状态识别：使用HMM模型识别牛市/熊市/震荡市场状态
- 波动率分析：实时监控市场波动率，调整交易参数
- 智能TP/SL设置：根据市场状态和波动率动态设置止盈止损
- 风险控制：总亏损监控、强制平仓、止损预测
- 盈亏平衡：自动移动止损到breakeven，保护利润
"""

import datetime as dt
import time
import json
import os
import numpy as np
import pandas as pd
from typing import Optional, Tuple, Dict, Any, List
import MetaTrader5 as mt5
from enum import Enum
import warnings
warnings.filterwarnings('ignore')

# 配置文件路径
CONFIG_FILE = "config.json"
MANUAL_MODIFIED_FILE = "manual_modified_positions.json"
MODEL_DATA_FILE = "market_model_data.json"

# 市场状态枚举
class MarketState(Enum):
    BULL = 0      # 牛市
    BEAR = 1      # 熊市  
    SIDEWAYS = 2  # 震荡市

# HMM配置
class HMMConfig:
    def __init__(self, n_states=3, n_observations=5, max_iterations=100, tolerance=1e-6, random_seed=42):
        self.n_states = n_states
        self.n_observations = n_observations
        self.max_iterations = max_iterations
        self.tolerance = tolerance
        self.random_seed = random_seed

# 简化版HMM模型（用于市场状态识别）
class SimpleHMM:
    def __init__(self, config: HMMConfig = None):
        self.config = config or HMMConfig()
        np.random.seed(self.config.random_seed)
        
        self.n_states = self.config.n_states
        self.n_observations = self.config.n_observations
        
        self.transition_matrix = None
        self.emission_matrix = None
        self.initial_probs = None
        self.is_fitted = False
    
    def _initialize_parameters(self):
        """初始化HMM参数"""
        self.transition_matrix = np.random.rand(self.n_states, self.n_states)
        self.transition_matrix = self.transition_matrix / self.transition_matrix.sum(axis=1, keepdims=True)
        
        self.emission_matrix = np.random.rand(self.n_states, self.n_observations)
        self.emission_matrix = self.emission_matrix / self.emission_matrix.sum(axis=1, keepdims=True)
        
        self.initial_probs = np.random.rand(self.n_states)
        self.initial_probs = self.initial_probs / self.initial_probs.sum()
    
    def fit_simple(self, observations):
        """简化的拟合方法"""
        self._initialize_parameters()
        
        # 基于观测序列的简单状态估计
        if len(observations) > 0:
            # 根据观测值的统计特征调整参数
            obs_mean = np.mean(observations)
            obs_std = np.std(observations)
            
            # 调整发射矩阵以反映观测模式
            for i in range(self.n_states):
                for j in range(self.n_observations):
                    if i == 0:  # 牛市状态 - 偏向高值观测
                        self.emission_matrix[i, j] = 0.1 + 0.8 * (j / (self.n_observations - 1))
                    elif i == 1:  # 熊市状态 - 偏向低值观测  
                        self.emission_matrix[i, j] = 0.9 - 0.8 * (j / (self.n_observations - 1))
                    else:  # 震荡市 - 均匀分布
                        self.emission_matrix[i, j] = 1.0 / self.n_observations
            
            # 归一化
            self.emission_matrix = self.emission_matrix / self.emission_matrix.sum(axis=1, keepdims=True)
        
        self.is_fitted = True
        return {'converged': True, 'iterations': 1}
    
    def predict_state(self, recent_observations):
        """预测当前市场状态"""
        if not self.is_fitted or len(recent_observations) == 0:
            return 2, [0.33, 0.33, 0.34]  # 默认震荡市
        
        # 简化的状态预测
        recent_mean = np.mean(recent_observations[-10:])  # 最近10个观测
        recent_trend = np.mean(np.diff(recent_observations[-5:]))  # 最近趋势
        
        # 基于统计特征判断状态
        if recent_trend > 0.5 and recent_mean > 2:
            probs = [0.7, 0.1, 0.2]  # 牛市概率高
            state = 0
        elif recent_trend < -0.5 and recent_mean < 2:
            probs = [0.1, 0.7, 0.2]  # 熊市概率高
            state = 1
        else:
            probs = [0.2, 0.2, 0.6]  # 震荡市概率高
            state = 2
        
        return state, probs

# 市场分析器
class MarketAnalyzer:
    def __init__(self):
        self.hmm_model = SimpleHMM()
        self.price_history = []
        self.volatility_history = []
        self.state_history = []
        self.atr_period = 14
    
    def update_market_data(self, symbol: str, lookback_bars: int = 100):
        """更新市场数据"""
        try:
            # 获取历史价格数据
            rates = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_H1, 0, lookback_bars)
            if rates is None or len(rates) == 0:
                return False
            
            prices = rates['close']
            highs = rates['high']
            lows = rates['low']
            
            # 计算收益率和波动率
            returns = np.diff(np.log(prices))
            volatility = np.std(returns) if len(returns) > 0 else 0.01
            
            # 计算ATR
            atr = self.calculate_atr(rates)
            
            # 更新历史数据
            self.price_history = prices.tolist()
            self.volatility_history.append(volatility)
            
            # 将价格变化转换为离散观测
            observations = self.price_to_observations(returns)
            
            # 拟合HMM模型
            if len(observations) > 10:
                self.hmm_model.fit_simple(observations)
                current_state, state_probs = self.hmm_model.predict_state(observations)
                self.state_history.append(current_state)
            
            return True
            
        except Exception as e:
            log(f"更新市场数据失败: {e}")
            return False
    
    def calculate_atr(self, rates, period=14):
        """计算平均真实波幅"""
        try:
            highs = rates['high']
            lows = rates['low']
            closes = rates['close']
            
            # 计算真实波幅
            tr1 = highs - lows
            tr2 = np.abs(highs - np.roll(closes, 1))
            tr3 = np.abs(lows - np.roll(closes, 1))
            
            true_ranges = np.maximum(tr1, np.maximum(tr2, tr3))
            
            # 计算ATR (简单移动平均)
            if len(true_ranges) >= period:
                atr = np.mean(true_ranges[-period:])
            else:
                atr = np.mean(true_ranges)
            
            return atr
            
        except Exception as e:
            log(f"计算ATR失败: {e}")
            return 0.001  # 默认值
    
    def price_to_observations(self, returns, n_bins=5):
        """将价格变化转换为离散观测"""
        if len(returns) == 0:
            return []
        
        # 使用分位数离散化
        try:
            quantiles = np.linspace(0, 1, n_bins + 1)
            thresholds = np.quantile(returns, quantiles)
            observations = np.digitize(returns, thresholds[1:-1])
            observations = np.clip(observations, 0, n_bins - 1)
            return observations.tolist()
        except:
            return [2] * len(returns)  # 默认中性值
    
    def get_current_market_state(self):
        """获取当前市场状态"""
        if len(self.state_history) == 0:
            return MarketState.SIDEWAYS, 0.6, "震荡市"
        
        current_state = self.state_history[-1]
        state_enum = MarketState(current_state)
        
        # 计算状态置信度
        recent_states = self.state_history[-5:]
        confidence = recent_states.count(current_state) / len(recent_states)
        
        state_names = {0: "牛市", 1: "熊市", 2: "震荡市"}
        state_name = state_names.get(current_state, "未知")
        
        return state_enum, confidence, state_name
    
    def get_volatility_metrics(self):
        """获取波动率指标"""
        if len(self.volatility_history) == 0:
            return {"current": 0.01, "avg": 0.01, "level": "正常"}
        
        current_vol = self.volatility_history[-1]
        avg_vol = np.mean(self.volatility_history[-20:]) if len(self.volatility_history) >= 20 else current_vol
        
        # 波动率水平判断
        if current_vol > avg_vol * 1.5:
            level = "高波动"
        elif current_vol < avg_vol * 0.7:
            level = "低波动"
        else:
            level = "正常"
        
        return {
            "current": current_vol,
            "avg": avg_vol,
            "level": level
        }

# 默认配置（移除固定止损价格）
DEFAULT_CONFIG = {
    # === MT5 登录信息 ===
    "MT5_LOGIN": 9504435,
    "MT5_PASSWORD": "Goodluck@1131422",
    "MT5_SERVER": "Bybit-Live",
    
    # === 动态止损设置 ===
    "SL_MODE": "DYNAMIC",  # DYNAMIC/FIXED_POINTS
    "SL_ATR_MULTIPLIER": 2.0,  # ATR倍数
    "SL_MIN_POINTS": 100.0,    # 最小止损点数
    "SL_MAX_POINTS": 1000.0,   # 最大止损点数
    "SL_VOLATILITY_ADJUSTMENT": True,  # 根据波动率调整止损

    # === 基于头寸大小的止损规则 ===
    "VOLUME_BASED_SL_ENABLED": True,
    "VOLUME_BASED_SL_RULES": [
        {"min_volume": 0.41, "sl_pips": 2},
        {"min_volume": 0.21, "sl_pips": 5}
    ],
    "VOLUME_BASED_PRIORITY": "HIGHEST",  # HIGHEST/HIGH
    
    # === TP设置（根据市场状态调整） ===
    "TP_ENABLED": True,
    "TP_ATR_MULTIPLIER": 3.0,
    "TP_BULL_MULTIPLIER": 1.5,    # 牛市TP倍数加成
    "TP_BEAR_MULTIPLIER": 0.8,    # 熊市TP倍数衰减
    "TP_STATIC": True,
    
    # === 市场状态相关设置 ===
    "MARKET_ANALYSIS_ENABLED": True,
    "STATE_UPDATE_INTERVAL": 10,   # 每次循环更新一次市场状态
    "MIN_CONFIDENCE_THRESHOLD": 0.6,  # 最小状态置信度
    
    # === 行为控制 ===
    "OVERRIDE": True,
    "ALWAYS_RESEND": True,
    "SL_EQUAL_EPS": 1e-6,
    "STRICT_SIDE_CHECK": True,
    "ONLY_MAGIC": -1,
    "SYMBOL_LIKE": "XAU",
    "DRY_RUN": False,
    
    # === 监听/保活 ===
    "POLL_INTERVAL": 2.0,
    "COOLDOWN_SECONDS": 8.0,
    "RELOGIN_BACKOFF_S": 5.0,
    "PRINT_HEARTBEAT_N": 30,
    
    # === Invalid stops 自适应扩展 ===
    "EXTRA_STOPS_BUFFER_POINTS": 10.0,
    "MAX_EXPAND_TRIES": 5,
    
    # === 动态配置控制 ===
    "CONFIG_CHECK_INTERVAL": 5.0,
    
    # === 风险控制 ===
    "RISK_CONTROL_ENABLED": True,
    "MAX_TOTAL_LOSS": 50.0,
    "FORCE_CLOSE_ALL_ON_LOSS": True,
    "SHOW_SL_PROJECTION": True,
    "RISK_CHECK_INTERVAL": 10,
    "FORCE_RISK_CHECK": False,
    "EMERGENCY_CLOSE_COMMENT": "Emergency_Risk_Control",
    "ACCOUNT_RISK_CONTROL": True,
    "ACCOUNT_RISK_BUFFER": 0.85,
    "MIN_SL_RISK_PER_ORDER": 5.0,
    "EARLY_CLOSE_THRESHOLD": 0.90,
    
    # === 盈亏平衡功能 ===
    "BREAKEVEN_ENABLED": True,
    "BREAKEVEN_MIN_PROFIT": 5.0,
    "BREAKEVEN_BUFFER_POINTS": 2.0,
    "MANUAL_MODIFIED_TRACKING": True,
    "BREAKEVEN_ONCE_ONLY": True,
    "RESET_MANUAL_MODIFIED": False
}

# 全局变量
config = DEFAULT_CONFIG.copy()
config_file_mtime = 0.0
manual_modified_positions = set()
position_sl_history = {}
breakeven_applied = set()
market_analyzer = MarketAnalyzer()
force_risk_check_count = 0  # 添加计数器防止无限重置

def log(msg: str):
    print(f"[{dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}")

def load_config():
    """加载配置文件"""
    global config, config_file_mtime
    
    try:
        if not os.path.exists(CONFIG_FILE):
            create_default_config()
        
        current_mtime = os.path.getmtime(CONFIG_FILE)
        if current_mtime == config_file_mtime:
            return False
        
        with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
            new_config = json.load(f)
        
        old_config = config.copy()
        for key in DEFAULT_CONFIG:
            if key in new_config:
                config[key] = new_config[key]
            else:
                config[key] = DEFAULT_CONFIG[key]
        
        config_file_mtime = current_mtime
        
        important_keys = ['SL_ATR_MULTIPLIER', 'TP_ATR_MULTIPLIER', 'SL_MODE', 'MARKET_ANALYSIS_ENABLED', 
                         'MAX_TOTAL_LOSS', 'RISK_CONTROL_ENABLED', 'BREAKEVEN_ENABLED']
        changed_keys = [key for key in important_keys if old_config.get(key) != config.get(key)]
        
        if changed_keys:
            log(f"配置已更新! 变更参数: {', '.join(changed_keys)}")
            for key in changed_keys:
                log(f"   {key}: {old_config.get(key)} → {config.get(key)}")
        
        return True
        
    except Exception as e:
        log(f"加载配置文件失败: {e}")
        return False

def create_default_config():
    """创建默认配置文件"""
    try:
        with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
            json.dump(DEFAULT_CONFIG, f, indent=4, ensure_ascii=False)
        log(f"已创建默认配置文件: {CONFIG_FILE}")
    except Exception as e:
        log(f"创建配置文件失败: {e}")

def calculate_dynamic_sl_distance(symbol: str, pos_type: int) -> float:
    """根据市场状态和波动率计算动态止损距离"""
    try:
        info = mt5.symbol_info(symbol)
        if info is None:
            return config['SL_MIN_POINTS'] * info.point if info else 0.001
        
        # 获取ATR数据
        rates = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_H1, 0, 50)
        if rates is None:
            return config['SL_MIN_POINTS'] * info.point
        
        atr = market_analyzer.calculate_atr(rates)
        
        # 基础止损距离 = ATR * 倍数
        base_distance = atr * config['SL_ATR_MULTIPLIER']
        
        # 根据市场状态调整
        market_state, confidence, state_name = market_analyzer.get_current_market_state()
        volatility_metrics = market_analyzer.get_volatility_metrics()
        
        adjustment_factor = 1.0
        
        # 市场状态调整
        if market_state == MarketState.BULL and pos_type == mt5.POSITION_TYPE_BUY:
            adjustment_factor *= 0.8  # 牛市多单，减少止损距离
        elif market_state == MarketState.BEAR and pos_type == mt5.POSITION_TYPE_SELL:
            adjustment_factor *= 0.8  # 熊市空单，减少止损距离
        elif market_state == MarketState.SIDEWAYS:
            adjustment_factor *= 1.2  # 震荡市，增加止损距离
        
        # 波动率调整
        if config['SL_VOLATILITY_ADJUSTMENT']:
            vol_level = volatility_metrics['level']
            if vol_level == "高波动":
                adjustment_factor *= 1.3
            elif vol_level == "低波动":
                adjustment_factor *= 0.8
        
        # 计算最终距离
        final_distance = base_distance * adjustment_factor
        
        # 应用最小最大限制
        min_distance = config['SL_MIN_POINTS'] * info.point
        max_distance = config['SL_MAX_POINTS'] * info.point
        
        final_distance = max(min_distance, min(final_distance, max_distance))
        
        log(f"动态止损计算 · {symbol} · ATR={atr:.5f} · 状态={state_name}({confidence:.2f}) · "
            f"波动={vol_level} · 距离={final_distance/info.point:.1f}点")
        
        return final_distance
        
    except Exception as e:
        log(f"计算动态止损失败: {e}")
        info = mt5.symbol_info(symbol)
        return config['SL_MIN_POINTS'] * info.point if info else 0.001

def calculate_dynamic_tp_distance(symbol: str, pos_type: int) -> float:
    """根据市场状态计算动态止盈距离"""
    try:
        info = mt5.symbol_info(symbol)
        if info is None:
            return 0.003

        # 获取ATR
        rates = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_H1, 0, 50)
        if rates is None:
            return config['TP_ATR_MULTIPLIER'] * 0.001

        atr = market_analyzer.calculate_atr(rates)
        base_distance = atr * config['TP_ATR_MULTIPLIER']

        # 根据市场状态调整TP
        market_state, confidence, state_name = market_analyzer.get_current_market_state()

        multiplier = 1.0
        if market_state == MarketState.BULL:
            multiplier = config.get('TP_BULL_MULTIPLIER', 1.5)
        elif market_state == MarketState.BEAR:
            multiplier = config.get('TP_BEAR_MULTIPLIER', 0.8)

        final_distance = base_distance * multiplier

        log(f"动态止盈计算 · {symbol} · ATR={atr:.5f} · 状态={state_name} · "
            f"倍数={multiplier} · 距离={final_distance/info.point:.1f}点")

        return final_distance

    except Exception as e:
        log(f"计算动态止盈失败: {e}")
        return 0.003

def check_volume_based_sl_rule(volume: float) -> Optional[float]:
    """检查头寸是否匹配基于手数的止损规则

    参数：
        volume: 订单手数

    返回：
        匹配的止损点数(pips)，如果未匹配返回None
    """
    try:
        if not config.get('VOLUME_BASED_SL_ENABLED', False):
            return None

        rules = config.get('VOLUME_BASED_SL_RULES', [])
        if not rules:
            return None

        # 按min_volume从大到小排序（确保正确匹配）
        sorted_rules = sorted(rules, key=lambda x: x.get('min_volume', 0), reverse=True)

        # 找到第一个匹配的规则
        for rule in sorted_rules:
            min_volume = rule.get('min_volume', 0)
            sl_pips = rule.get('sl_pips', 0)

            if volume >= min_volume and sl_pips > 0:
                log(f"✓ 匹配头寸规则 · 手数={volume:.2f} >= {min_volume:.2f} · 止损={sl_pips} pips")
                return float(sl_pips)

        return None

    except Exception as e:
        log(f"检查头寸规则失败: {e}")
        return None

def calculate_sl_from_pips(symbol: str, pos_type: int, price_open: float, pips: float) -> float:
    """根据pips计算止损价格

    参数：
        symbol: 交易品种
        pos_type: 订单类型
        price_open: 开仓价格
        pips: 止损点数

    返回：
        止损价格
    """
    try:
        info = mt5.symbol_info(symbol)
        if info is None:
            raise RuntimeError(f"无法获取品种信息: {symbol}")

        # 对于5位小数品种（如XAUUSD），1 pip = 10 points
        # 对于3位小数品种（如EURUSD），1 pip = 10 points
        # 通用公式：距离 = pips * 10 * point
        distance = pips * 10 * info.point

        if pos_type == mt5.POSITION_TYPE_BUY:
            raw_sl = price_open - distance
        else:
            raw_sl = price_open + distance

        # 应用价格约束
        want_above_last = (pos_type == mt5.POSITION_TYPE_SELL)
        adjusted_sl = _respect_rules(symbol, raw_sl, want_above_last)

        return adjusted_sl

    except Exception as e:
        log(f"从pips计算止损失败: {e}")
        return _sl_fallback_from_points(symbol, pos_type, price_open, 100.0)

def make_target_sl_dynamic(symbol: str, pos, all_positions=None) -> Tuple[Optional[float], str]:
    """动态计算目标止损价格（含账户风险控制和头寸规则）

    参数：
        symbol: 交易品种
        pos: 当前持仓对象
        all_positions: 所有持仓列表（用于账户风险计算）

    返回：
        (止损价格, 方法描述)
    """
    try:
        # 【优先】检查基于头寸大小的固定止损规则
        volume_sl_pips = check_volume_based_sl_rule(pos.volume)

        if volume_sl_pips is not None:
            # 匹配到头寸规则，使用固定pips止损
            priority = config.get('VOLUME_BASED_PRIORITY', 'HIGHEST')

            if priority == 'HIGHEST':
                # 最高优先级：直接使用，不受其他限制
                sl_price = calculate_sl_from_pips(symbol, pos.type, pos.price_open, volume_sl_pips)
                method = f"头寸规则({volume_sl_pips}pips)"
                return sl_price, method
            else:
                # HIGH优先级：受账户风险控制约束
                sl_price_candidate = calculate_sl_from_pips(symbol, pos.type, pos.price_open, volume_sl_pips)

                # 检查是否需要进一步收紧以满足账户风险
                if config.get('ACCOUNT_RISK_CONTROL', False) and all_positions is not None:
                    info = mt5.symbol_info(symbol)
                    if info:
                        # 计算当前pips对应的距离
                        current_distance = abs(sl_price_candidate - pos.price_open)

                        # 计算允许的最大距离
                        max_allowed_distance = calculate_max_allowed_sl_distance(symbol, pos, all_positions)

                        if max_allowed_distance is not None and max_allowed_distance < current_distance:
                            # 需要收紧
                            log(f"⚠️ 头寸规则({volume_sl_pips}pips)超出账户风险限制，自动收紧")
                            distance = max_allowed_distance

                            if pos.type == mt5.POSITION_TYPE_BUY:
                                raw_sl = pos.price_open - distance
                            else:
                                raw_sl = pos.price_open + distance

                            want_above_last = (pos.type == mt5.POSITION_TYPE_SELL)
                            sl_price = _respect_rules(symbol, raw_sl, want_above_last)
                            method = f"头寸规则({volume_sl_pips}pips)+风险限制"
                            return sl_price, method

                method = f"头寸规则({volume_sl_pips}pips)"
                return sl_price_candidate, method

        # 没有匹配头寸规则，使用动态止损
        if config['SL_MODE'] == 'DYNAMIC':
            # 动态止损模式
            distance = calculate_dynamic_sl_distance(symbol, pos.type)
            info = mt5.symbol_info(symbol)

            # 应用账户风险限制
            if config.get('ACCOUNT_RISK_CONTROL', False) and all_positions is not None:
                max_allowed_distance = calculate_max_allowed_sl_distance(symbol, pos, all_positions)

                if max_allowed_distance is not None and max_allowed_distance < distance:
                    # 风险受限，需要收紧止损
                    original_distance = distance
                    distance = max_allowed_distance

                    # 应用最小距离限制
                    min_distance = config['SL_MIN_POINTS'] * info.point
                    if distance < min_distance:
                        distance = min_distance
                        log(f"⚠️ 风险限制冲突 · ticket={pos.ticket} · 风险限制={max_allowed_distance/info.point:.1f}点 < 最小限制={config['SL_MIN_POINTS']:.1f}点")

                    distance_points = distance / info.point if info.point > 0 else 0
                    original_points = original_distance / info.point if info.point > 0 else 0
                    log(f"🔒 应用账户风险限制 · ticket={pos.ticket} · 止损从 {original_points:.1f}点 收紧到 {distance_points:.1f}点")

            if pos.type == mt5.POSITION_TYPE_BUY:
                # 多单止损在下方
                raw_sl = pos.price_open - distance
            else:
                # 空单止损在上方
                raw_sl = pos.price_open + distance

            # 应用价格约束
            want_above_last = (pos.type == mt5.POSITION_TYPE_SELL)
            adjusted_sl = _respect_rules(symbol, raw_sl, want_above_last)

            method = "动态止损" if not config.get('ACCOUNT_RISK_CONTROL', False) else "动态止损+风险控制"
            return adjusted_sl, method

        else:
            # 固定点数模式（保留原有逻辑）
            return _sl_fallback_from_points(symbol, pos.type, pos.price_open, config['SL_MIN_POINTS']), "固定点数"

    except Exception as e:
        log(f"计算动态止损失败: {e}")
        return None, f"错误: {e}"

# 保留原有的辅助函数
def _mt5_connected() -> bool:
    try:
        acc = mt5.account_info()
        return acc is not None and acc.login == config['MT5_LOGIN']
    except Exception:
        return False

def connect_mt5_blocking():
    while True:
        try:
            if not mt5.initialize():
                log(f"initialize失败: {mt5.last_error()}")
                time.sleep(config['RELOGIN_BACKOFF_S'])
                continue
            
            if not mt5.login(login=config['MT5_LOGIN'], password=config['MT5_PASSWORD'], server=config['MT5_SERVER']):
                err = mt5.last_error()
                log(f"登录失败: {err}")
                try: mt5.shutdown()
                except Exception: pass
                time.sleep(config['RELOGIN_BACKOFF_S'])
                continue
            
            acc = mt5.account_info()
            if acc is None:
                log(f"account_info失败: {mt5.last_error()}")
                try: mt5.shutdown()
                except Exception: pass
                time.sleep(config['RELOGIN_BACKOFF_S'])
                continue
            
            log(f"已连接MT5 · login={acc.login} · server={config['MT5_SERVER']}")
            return
            
        except Exception as e:
            log(f"连接异常: {e}")
            try: mt5.shutdown()
            except Exception: pass
            time.sleep(config['RELOGIN_BACKOFF_S'])

def ensure_symbol(symbol: str) -> None:
    info = mt5.symbol_info(symbol)
    if info is None: 
        raise RuntimeError(f"无法获取品种信息: {symbol}")
    if not info.visible:
        if not mt5.symbol_select(symbol, True):
            raise RuntimeError(f"无法激活品种: {symbol}")

def get_stop_constraints(symbol: str) -> Tuple[float, float]:
    info = mt5.symbol_info(symbol)
    if info is None: 
        raise RuntimeError(f"无法获取品种信息: {symbol}")
    return info.trade_stops_level * info.point, info.trade_freeze_level * info.point

def get_tick(symbol: str) -> Tuple[float, float]:
    tick = mt5.symbol_info_tick(symbol)
    if tick is None: 
        raise RuntimeError(f"无法获取最新报价: {symbol}")
    return tick.bid, tick.ask

def get_price_step(info: mt5.SymbolInfo) -> float:
    step = getattr(info, "trade_tick_size", 0.0) or 0.0
    if step and step > 0: 
        return step
    return info.point if info.point and info.point > 0 else 0.0

def quantize_price(info: mt5.SymbolInfo, price: float) -> float:
    step = get_price_step(info)
    if step and step > 0: 
        return round(price / step) * step
    return round(price, info.digits)

def fmt_price(symbol: str, price: Optional[float]) -> str:
    if price is None: 
        return "—"
    info = mt5.symbol_info(symbol)
    digits = info.digits if info else 2
    return f"{price:.{digits}f}"

def _respect_rules(symbol: str, raw_price: float, want_above_last: bool) -> float:
    info = mt5.symbol_info(symbol)
    if info is None: 
        raise RuntimeError(f"无法获取品种信息: {symbol}")
    
    stops, freeze = get_stop_constraints(symbol)
    bid, ask = get_tick(symbol)
    last = ask if want_above_last else bid
    min_dist = max(stops, freeze)
    
    adj = raw_price
    if abs(raw_price - last) < min_dist:
        adj = last + min_dist if raw_price >= last else last - min_dist
    
    return quantize_price(info, adj)

def _sl_fallback_from_points(symbol: str, pos_type: int, price_open: float, points: float) -> float:
    info = mt5.symbol_info(symbol)
    if info is None: 
        raise RuntimeError(f"无法获取品种信息: {symbol}")
    
    offset = points * info.point
    raw = price_open - offset if pos_type == mt5.POSITION_TYPE_BUY else price_open + offset
    want_above_last = (pos_type == mt5.POSITION_TYPE_SELL)
    return _respect_rules(symbol, raw, want_above_last)

def target_tp_for_position_dynamic(symbol: str, pos_type: int, price_open: float) -> float:
    """动态计算TP价格"""
    distance = calculate_dynamic_tp_distance(symbol, pos_type)
    
    if pos_type == mt5.POSITION_TYPE_BUY:
        raw_tp = price_open + distance
    else:
        raw_tp = price_open - distance
    
    want_above_last = (pos_type == mt5.POSITION_TYPE_BUY)
    return _respect_rules(symbol, raw_tp, want_above_last)

# 其他保留的功能函数
def load_manual_modified_data():
    global manual_modified_positions, position_sl_history, breakeven_applied
    try:
        if os.path.exists(MANUAL_MODIFIED_FILE):
            with open(MANUAL_MODIFIED_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
                manual_modified_positions = set(data.get('manual_modified', []))
                position_sl_history = {int(k): v for k, v in data.get('sl_history', {}).items()}
                breakeven_applied = set(data.get('breakeven_applied', []))

                # 【强化保护】从SL历史中恢复盈亏平衡标记
                recovered_breakeven = 0
                for ticket, history in position_sl_history.items():
                    if isinstance(history, list):
                        for entry in history:
                            if isinstance(entry, str) and entry.startswith('BREAKEVEN_'):
                                if ticket not in breakeven_applied:
                                    breakeven_applied.add(ticket)
                                    recovered_breakeven += 1
                                if ticket not in manual_modified_positions:
                                    manual_modified_positions.add(ticket)
                                break

                if recovered_breakeven > 0:
                    log(f"从SL历史中恢复了 {recovered_breakeven} 个盈亏平衡保护标记")
                    save_manual_modified_data()  # 保存恢复的标记

    except Exception as e:
        log(f"加载人工修改记录失败: {e}")

def save_manual_modified_data():
    try:
        data = {
            'manual_modified': list(manual_modified_positions),
            'sl_history': {str(k): v for k, v in position_sl_history.items()},
            'breakeven_applied': list(breakeven_applied)
        }
        with open(MANUAL_MODIFIED_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    except Exception as e:
        log(f"保存人工修改记录失败: {e}")

def detect_manual_modification(ticket: int, current_sl: Optional[float]):
    if not config['MANUAL_MODIFIED_TRACKING']:
        return False
    
    if ticket in manual_modified_positions:
        return True
    
    if ticket in position_sl_history and current_sl is not None:
        history = position_sl_history[ticket]
        if len(history) > 0:
            tolerance = config.get('SL_EQUAL_EPS', 1e-6)
            if not any(abs(current_sl - hist_sl) <= tolerance for hist_sl in history):
                manual_modified_positions.add(ticket)
                save_manual_modified_data()
                return True
    
    return False

def update_sl_history(ticket: int, sl: Optional[float]):
    if not config['MANUAL_MODIFIED_TRACKING'] or sl is None:
        return
    
    if ticket not in position_sl_history:
        position_sl_history[ticket] = []
    
    history = position_sl_history[ticket]
    tolerance = config.get('SL_EQUAL_EPS', 1e-6)
    if not history or abs(sl - history[-1]) > tolerance:
        history.append(sl)
        if len(history) > 10:
            history.pop(0)

def calculate_breakeven_sl(symbol: str, pos_type: int, price_open: float) -> float:
    """计算盈亏平衡止损价格"""
    info = mt5.symbol_info(symbol)
    if info is None:
        raise RuntimeError(f"无法获取品种信息: {symbol}")
    
    buffer = config['BREAKEVEN_BUFFER_POINTS'] * info.point
    
    if pos_type == mt5.POSITION_TYPE_BUY:
        raw_sl = price_open + buffer
        want_above_last = False
    else:
        raw_sl = price_open - buffer
        want_above_last = True
    
    return _respect_rules(symbol, raw_sl, want_above_last)

def should_apply_breakeven(pos) -> Tuple[bool, str]:
    """判断是否应该应用盈亏平衡（强化保护版）"""
    if not config['BREAKEVEN_ENABLED']:
        return False, "盈亏平衡功能未启用"

    ticket = pos.ticket

    # 【强化保护1】检查盈亏平衡记录 - 这是最重要的检查
    if config['BREAKEVEN_ONCE_ONLY'] and ticket in breakeven_applied:
        return False, "已执行过盈亏平衡（记录保护）"

    # 【强化保护2】检查是否已被标记为人工修改
    if ticket in manual_modified_positions:
        return False, "订单已被标记为人工修改（可能已应用盈亏平衡）"

    # 【强化保护3】检测当前SL是否已经接近盈亏平衡位置
    try:
        expected_breakeven_sl = calculate_breakeven_sl(pos.symbol, pos.type, pos.price_open)
        if pos.sl and abs(pos.sl - expected_breakeven_sl) <= config.get('SL_EQUAL_EPS', 1e-6):
            # 如果当前SL已经是盈亏平衡位置，标记为已应用并保护
            if ticket not in breakeven_applied:
                breakeven_applied.add(ticket)
                manual_modified_positions.add(ticket)
                save_manual_modified_data()
                log(f"检测到 ticket={ticket} 已处于盈亏平衡位置，添加保护标记")
            return False, "止损已是盈亏平衡位置（自动保护）"
    except Exception:
        pass  # 计算失败时继续其他检查

    # 【强化保护4】检测人工修改
    if detect_manual_modification(ticket, pos.sl):
        return False, "止损被人工修改过"

    if pos.profit < config['BREAKEVEN_MIN_PROFIT']:
        return False, f"盈利不足({pos.profit:.2f} < {config['BREAKEVEN_MIN_PROFIT']})"

    try:
        target_sl = calculate_breakeven_sl(pos.symbol, pos.type, pos.price_open)

        if pos.sl and pos.sl > 0:
            if pos.type == mt5.POSITION_TYPE_BUY:
                if target_sl <= pos.sl:
                    return False, f"盈亏平衡止损不够优势({target_sl:.5f} <= {pos.sl:.5f})"
            else:
                if target_sl >= pos.sl:
                    return False, f"盈亏平衡止损不够优势({target_sl:.5f} >= {pos.sl:.5f})"

        return True, "满足盈亏平衡条件"

    except Exception as e:
        return False, f"计算失败: {e}"

def calculate_current_pnl(positions) -> Tuple[float, float, int]:
    """计算当前总盈亏"""
    total_pnl = 0.0
    total_loss = 0.0
    position_count = 0

    for pos in positions:
        pnl = pos.profit + pos.swap  # 包含掉期费用
        total_pnl += pnl
        if pnl < 0:
            total_loss += abs(pnl)
        position_count += 1

    return total_pnl, total_loss, position_count

def estimate_loss_at_sl(pos) -> float:
    """估算某个订单在止损触发时的潜在亏损

    返回：
        预估亏损金额（负数表示亏损）
    """
    try:
        if not pos.sl or pos.sl == 0:
            # 没有止损，无法估算
            return 0.0

        info = mt5.symbol_info(pos.symbol)
        if info is None:
            return 0.0

        # 计算价格差异
        if pos.type == mt5.POSITION_TYPE_BUY:
            # 多单：SL在下方，触发时亏损
            price_diff = pos.sl - pos.price_open
        else:
            # 空单：SL在上方，触发时亏损
            price_diff = pos.price_open - pos.sl

        # 计算点值（每点价值）
        # 对于大多数品种：点值 = (合约大小 * 手数) / 账户货币换算
        tick_value = info.trade_tick_value
        tick_size = info.trade_tick_size

        if tick_size > 0:
            points_diff = price_diff / tick_size
            estimated_pnl = points_diff * tick_value * pos.volume
        else:
            # 备用计算方法
            contract_size = info.trade_contract_size
            estimated_pnl = price_diff * contract_size * pos.volume

        # 考虑当前已有的浮亏/浮盈和掉期
        # 注意：这里只返回SL触发时的额外亏损
        return estimated_pnl

    except Exception as e:
        log(f"估算SL风险失败 ticket={pos.ticket}: {e}")
        return 0.0

def calculate_total_sl_risk(positions) -> Tuple[float, Dict[int, float]]:
    """计算所有订单的总止损风险

    返回：
        (总SL风险金额, {ticket: 风险金额})
    """
    total_risk = 0.0
    risk_detail = {}

    for pos in positions:
        if pos.sl and pos.sl > 0:
            sl_loss = estimate_loss_at_sl(pos)
            # 只计算负值（亏损）
            if sl_loss < 0:
                risk_detail[pos.ticket] = abs(sl_loss)
                total_risk += abs(sl_loss)

    return total_risk, risk_detail

def calculate_max_allowed_sl_distance(symbol: str, pos, all_positions) -> Optional[float]:
    """基于账户风险计算允许的最大止损距离

    参数：
        symbol: 交易品种
        pos: 当前持仓
        all_positions: 所有持仓列表

    返回：
        允许的最大SL距离（价格差），如果无限制则返回None
    """
    try:
        if not config.get('ACCOUNT_RISK_CONTROL', False):
            return None  # 未启用账户风险控制

        # 计算当前其他订单的总SL风险
        total_other_risk = 0.0
        for p in all_positions:
            if p.ticket != pos.ticket and p.sl and p.sl > 0:
                sl_loss = estimate_loss_at_sl(p)
                if sl_loss < 0:
                    total_other_risk += abs(sl_loss)

        # 计算总风险限额
        max_total_risk = config['MAX_TOTAL_LOSS'] * config.get('ACCOUNT_RISK_BUFFER', 0.85)

        # 当前订单可用的风险额度
        remaining_risk = max_total_risk - total_other_risk

        # 确保至少有最小风险额度
        min_risk = config.get('MIN_SL_RISK_PER_ORDER', 5.0)
        if remaining_risk < min_risk:
            log(f"⚠️ 风险预算紧张 · ticket={pos.ticket} · 剩余额度={remaining_risk:.2f} < 最小要求={min_risk:.2f}")
            remaining_risk = min_risk

        # 将风险额度转换为价格距离
        info = mt5.symbol_info(symbol)
        if info is None:
            return None

        tick_value = info.trade_tick_value
        tick_size = info.trade_tick_size

        if tick_value > 0 and tick_size > 0 and pos.volume > 0:
            # 反推价格距离：风险 = 距离/tick_size * tick_value * volume
            # 距离 = 风险 * tick_size / (tick_value * volume)
            max_distance = (remaining_risk * tick_size) / (tick_value * pos.volume)
            return max_distance
        else:
            # 备用方法
            contract_size = info.trade_contract_size
            if contract_size > 0 and pos.volume > 0:
                max_distance = remaining_risk / (contract_size * pos.volume)
                return max_distance

        return None

    except Exception as e:
        log(f"计算最大允许SL距离失败: {e}")
        return None

def close_all_positions(comment: str = None) -> Tuple[int, int]:
    """关闭所有持仓（修复版）"""
    if comment is None:
        comment = config.get('EMERGENCY_CLOSE_COMMENT', 'Emergency_Close')
    
    positions = mt5.positions_get()
    if not positions:
        log("没有持仓需要平仓")
        return 0, 0
    
    success_count = 0
    fail_count = 0
    
    log(f"准备平仓 {len(positions)} 个持仓...")
    
    for pos in positions:
        try:
            # 确保品种可用
            ensure_symbol(pos.symbol)
            
            tick = mt5.symbol_info_tick(pos.symbol)
            if not tick:
                log(f"✗ 无法获取 {pos.symbol} 报价，跳过 ticket={pos.ticket}")
                fail_count += 1
                continue
            
            # 修复：正确的价格方向
            # 买单平仓用bid价格（卖出），卖单平仓用ask价格（买入）
            price = tick.bid if pos.type == mt5.POSITION_TYPE_BUY else tick.ask
            
            request = {
                "action": mt5.TRADE_ACTION_DEAL,
                "position": pos.ticket,
                "symbol": pos.symbol,
                "volume": pos.volume,
                "type": mt5.ORDER_TYPE_SELL if pos.type == mt5.POSITION_TYPE_BUY else mt5.ORDER_TYPE_BUY,
                "price": price,
                "deviation": 50,
                "comment": comment,
                "type_time": mt5.ORDER_TIME_GTC,
                "type_filling": mt5.ORDER_FILLING_IOC,
            }
            
            log(f"发送平仓请求: ticket={pos.ticket} symbol={pos.symbol} volume={pos.volume} price={price}")
            
            result = mt5.order_send(request)
            
            if result is None:
                log(f"✗ 平仓失败 ticket={pos.ticket}: order_send返回None, 错误={mt5.last_error()}")
                fail_count += 1
            elif result.retcode == mt5.TRADE_RETCODE_DONE:
                log(f"✓ 平仓成功 ticket={pos.ticket} deal={result.deal} volume={result.volume}")
                success_count += 1
            else:
                log(f"✗ 平仓失败 ticket={pos.ticket}: retcode={result.retcode} comment={result.comment}")
                fail_count += 1
                
        except Exception as e:
            log(f"✗ 平仓异常 ticket={pos.ticket}: {e}")
            fail_count += 1
    
    log(f"平仓完成: 成功={success_count}, 失败={fail_count}")
    return success_count, fail_count

def print_risk_summary(positions):
    """打印风险摘要（增强版，含SL风险分析）"""
    if not config['RISK_CONTROL_ENABLED']:
        return

    try:
        total_pnl, total_loss, pos_count = calculate_current_pnl(positions)

        # 计算SL风险
        total_sl_risk, sl_risk_detail = calculate_total_sl_risk(positions)

        # 当前浮亏风险等级
        early_threshold = config['MAX_TOTAL_LOSS'] * config.get('EARLY_CLOSE_THRESHOLD', 0.90)
        risk_level = "✅ 安全"
        if total_loss > config['MAX_TOTAL_LOSS'] * 0.7:
            risk_level = "⚠️ 警告"
        if total_loss >= early_threshold:
            risk_level = "🚨 危险"

        # SL风险等级
        max_sl_risk = config['MAX_TOTAL_LOSS'] * config.get('ACCOUNT_RISK_BUFFER', 0.85)
        sl_risk_level = "✅ 良好"
        if total_sl_risk > max_sl_risk * 0.8:
            sl_risk_level = "⚠️ 偏高"
        if total_sl_risk >= max_sl_risk:
            sl_risk_level = "🚨 超限"

        log(f"╔═══ 风险摘要 ═══")
        log(f"║ 持仓数量: {pos_count}")
        log(f"║")
        log(f"║ 【当前浮动盈亏】")
        log(f"║   总盈亏: {total_pnl:+.2f} USD")
        log(f"║   浮动亏损: -{total_loss:.2f} USD")
        log(f"║   提前平仓阈值: -{early_threshold:.2f} USD")
        log(f"║   最大亏损限制: -{config['MAX_TOTAL_LOSS']:.2f} USD")
        log(f"║   浮亏水平: {risk_level}")

        if config.get('ACCOUNT_RISK_CONTROL', False):
            log(f"║")
            log(f"║ 【止损风险分析】")
            log(f"║   总SL风险: -{total_sl_risk:.2f} USD")
            log(f"║   风险限额: -{max_sl_risk:.2f} USD")
            log(f"║   剩余额度: {max(0, max_sl_risk - total_sl_risk):.2f} USD")
            log(f"║   SL风险水平: {sl_risk_level}")

            # 显示各订单SL风险（如果订单不多）
            if len(sl_risk_detail) <= 5 and len(sl_risk_detail) > 0:
                log(f"║   订单明细:")
                for ticket, risk in sl_risk_detail.items():
                    log(f"║     ticket={ticket}: -{risk:.2f} USD")

        log(f"╚═══════════════")

        # 警告提示
        if total_loss >= early_threshold:
            log(f"🚨 紧急警告: 当前浮亏 {total_loss:.2f} USD 已达到提前平仓阈值 {early_threshold:.2f} USD!")

        if config.get('ACCOUNT_RISK_CONTROL', False) and total_sl_risk >= max_sl_risk:
            log(f"⚠️ 警告: 总SL风险 {total_sl_risk:.2f} USD 已超过限额 {max_sl_risk:.2f} USD!")
            log(f"   新订单的止损将被自动收紧以控制总风险")

    except Exception as e:
        log(f"风险摘要计算失败: {e}")

def need_process_position(pos, target_adj_sl: Optional[float], target_adj_tp: Optional[float]) -> Tuple[bool, bool]:
    if config['ONLY_MAGIC'] >= 0 and pos.magic != config['ONLY_MAGIC']:
        return (False, False)
    if config['SYMBOL_LIKE'] and config['SYMBOL_LIKE'] not in pos.symbol:
        return (False, False)

    if config['STRICT_SIDE_CHECK'] and config['TP_ENABLED'] and target_adj_tp is not None:
        if (pos.type == mt5.POSITION_TYPE_BUY and target_adj_tp <= pos.price_open) or \
           (pos.type == mt5.POSITION_TYPE_SELL and target_adj_tp >= pos.price_open):
            target_adj_tp = None

    # SL需求判定
    if target_adj_sl is not None:
        if pos.sl and pos.sl > 0:
            need_sl = (config['OVERRIDE'] and 
                      (config['ALWAYS_RESEND'] or 
                       abs(pos.sl - target_adj_sl) > config['SL_EQUAL_EPS']))
        else:
            need_sl = True
    else:
        need_sl = False

    # TP需求判定
    need_tp = False
    if config['TP_ENABLED'] and target_adj_tp is not None:
        if pos.tp and pos.tp > 0:
            need_tp = False if config['TP_STATIC'] else (
                config['OVERRIDE'] and 
                (config['ALWAYS_RESEND'] or 
                 abs(pos.tp - target_adj_tp) > config['SL_EQUAL_EPS']))
        else:
            need_tp = True

    return (need_sl, need_tp)

def send_sltp_with_expand(ticket: int, symbol: str, pos_type: int,
                          sl: Optional[float], tp: Optional[float],
                          allow_tp_change: bool, locked_tp_value: Optional[float]) -> Tuple[bool, str, Optional[float], Optional[float]]:
    """发送SL/TP，若Invalid stops自动扩展重试"""
    
    want_above_last_for_sl = (pos_type == mt5.POSITION_TYPE_SELL) if sl is not None else None
    want_above_last_for_tp = (pos_type == mt5.POSITION_TYPE_BUY) if (tp is not None and allow_tp_change) else None

    info = mt5.symbol_info(symbol)
    point = info.point if info else 0.0

    cur_sl = sl
    cur_tp = (tp if allow_tp_change else locked_tp_value)

    def _try_send(slv: Optional[float], tpv: Optional[float]):
        req = {
            "action": mt5.TRADE_ACTION_SLTP,
            "position": ticket,
            "sl": slv if slv else 0.0,
            "tp": tpv if tpv else 0.0,
            "deviation": 50,
        }
        result = mt5.order_send(req)
        if result is None:
            return False, f"order_send None: {mt5.last_error()}"
        if result.retcode != mt5.TRADE_RETCODE_DONE:
            return False, f"ret={result.retcode} msg={result.comment}"
        return True, "OK"

    ok, msg = _try_send(cur_sl, cur_tp)
    if ok:
        return True, msg, cur_sl, cur_tp

    if ("Invalid stops" not in msg) and ("invalid price" not in msg.lower()):
        return False, msg, cur_sl, cur_tp

    # 冻结区检测
    stops, freeze = get_stop_constraints(symbol)
    bid, ask = get_tick(symbol)

    def _distance_ok(target: Optional[float], want_above: Optional[bool]) -> bool:
        if target is None or want_above is None:
            return True
        last = (ask if want_above else bid)
        return abs(target - last) >= freeze

    if not _distance_ok(cur_sl, want_above_last_for_sl) or \
       (allow_tp_change and not _distance_ok(cur_tp, want_above_last_for_tp)):
        return False, "Freeze zone", cur_sl, cur_tp

    # 自适应扩展
    expand_factor = 1.0
    for i in range(config['MAX_EXPAND_TRIES']):
        expand_factor *= 1.5
        extra = config['EXTRA_STOPS_BUFFER_POINTS'] * expand_factor * point
        bid, ask = get_tick(symbol)
        min_need = max(stops, freeze) + extra

        if cur_sl is not None:
            last = ask if (want_above_last_for_sl is True) else bid
            cur_sl = (last + min_need) if (cur_sl >= last) else (last - min_need)
            cur_sl = quantize_price(info, cur_sl)

        if allow_tp_change and cur_tp is not None:
            last = ask if (want_above_last_for_tp is True) else bid
            cur_tp = (last + min_need) if (cur_tp >= last) else (last - min_need)
            cur_tp = quantize_price(info, cur_tp)

        ok, msg = _try_send(cur_sl, cur_tp)
        if ok:
            return True, msg, cur_sl, cur_tp
        if "No changes" in msg:
            return True, msg, cur_sl, cur_tp

        if "Invalid stops" in msg:
            bid, ask = get_tick(symbol)
            if (cur_sl is not None and abs(cur_sl - (ask if (want_above_last_for_sl is True) else bid)) < freeze):
                return False, "Freeze zone", cur_sl, cur_tp
            if allow_tp_change and cur_tp is not None and abs(cur_tp - (ask if (want_above_last_for_tp is True) else bid)) < freeze:
                return False, "Freeze zone", cur_sl, cur_tp

    return False, msg, cur_sl, cur_tp

def print_market_status():
    """打印市场状态信息"""
    if not config['MARKET_ANALYSIS_ENABLED']:
        return
    
    try:
        market_state, confidence, state_name = market_analyzer.get_current_market_state()
        volatility_metrics = market_analyzer.get_volatility_metrics()
        
        log(f"市场状态 · {state_name} (置信度: {confidence:.2f}) · 波动率: {volatility_metrics['level']}")
        log(f"   当前波动率: {volatility_metrics['current']:.4f} · 平均: {volatility_metrics['avg']:.4f}")
        
    except Exception as e:
        log(f"打印市场状态失败: {e}")

def reset_breakeven_marks():
    """重置人工修改标记（强化版 - 保护盈亏平衡）"""
    global breakeven_applied, manual_modified_positions

    if config.get('RESET_MANUAL_MODIFIED', False):
        old_count = len(manual_modified_positions)

        # 【关键修改】不清除 breakeven_applied，保持盈亏平衡保护
        # breakeven_applied.clear()  # 注释掉，保护盈亏平衡记录

        # 【关键修改】不完全清除 manual_modified_positions
        # 保留那些已应用盈亏平衡的位置标记
        positions_to_keep = set()
        for ticket in manual_modified_positions:
            if ticket in breakeven_applied:
                positions_to_keep.add(ticket)

        # 只清除非盈亏平衡的人工修改标记
        cleared_count = len(manual_modified_positions) - len(positions_to_keep)
        manual_modified_positions = positions_to_keep

        save_manual_modified_data()
        log(f"已重置 {cleared_count} 个人工修改标记，保护了 {len(positions_to_keep)} 个盈亏平衡位置")
        log(f"盈亏平衡保护记录保持不变：{len(breakeven_applied)} 个位置")
        config['RESET_MANUAL_MODIFIED'] = False  # 重置配置项

def watchdog_loop():
    """主监控循环（修复版）"""
    global force_risk_check_count
    
    last_action_at: Dict[int, float] = {}
    loop_count = 0
    last_config_check = 0.0
    last_market_update = 0.0

    while True:
        now = time.time()
        
        # 定期检查配置文件更新
        if now - last_config_check >= config['CONFIG_CHECK_INTERVAL']:
            load_config()
            last_config_check = now
        
        if not _mt5_connected():
            log("掉线，重连中...")
            connect_mt5_blocking()

        try:
            positions = mt5.positions_get()
            if positions is None:
                err = mt5.last_error()
                log(f"positions_get失败: {err}")
                time.sleep(config['RELOGIN_BACKOFF_S'])
                continue

            processed = changed = skipped = failed = 0
            
            # 更新市场数据
            if config['MARKET_ANALYSIS_ENABLED'] and (loop_count % config['STATE_UPDATE_INTERVAL'] == 0):
                if len(positions) > 0:
                    # 使用第一个持仓的品种更新市场数据
                    symbol = positions[0].symbol
                    if market_analyzer.update_market_data(symbol):
                        print_market_status()

            # 风险控制检查（修复版）
            force_check = config.get('FORCE_RISK_CHECK', False)
            should_check = (loop_count % config['RISK_CHECK_INTERVAL'] == 0) or force_check
            
            if config['RISK_CONTROL_ENABLED'] and should_check:
                if force_check:
                    log("🔍 手动触发风险检查...")
                    force_risk_check_count += 1
                    # 只在检查完成后重置，而不是立即重置
                
                total_pnl, total_loss, pos_count = calculate_current_pnl(positions)
                
                # 打印当前风险状态
                print_risk_summary(positions)

                # 检查是否需要强制平仓（使用提前平仓阈值）
                early_threshold = config['MAX_TOTAL_LOSS'] * config.get('EARLY_CLOSE_THRESHOLD', 0.90)
                if config['FORCE_CLOSE_ALL_ON_LOSS'] and total_loss >= early_threshold:
                    log(f"🚨 紧急风险控制触发!")
                    log(f"   当前亏损: -{total_loss:.2f} USD")
                    log(f"   最大限制: -{config['MAX_TOTAL_LOSS']:.2f} USD")
                    log("🔴 开始强制平仓所有持仓...")
                    
                    if not config['DRY_RUN']:
                        success, failed_close = close_all_positions()
                        log(f"📊 平仓结果: 成功 {success} 笔，失败 {failed_close} 笔")
                        
                        # 如果有失败的平仓，等待后重试
                        if failed_close > 0:
                            log(f"⏳ 等待5秒后重试失败的平仓...")
                            time.sleep(5)
                            positions_retry = mt5.positions_get()
                            if positions_retry and len(positions_retry) > 0:
                                log(f"🔄 重试平仓剩余 {len(positions_retry)} 个持仓...")
                                success2, failed2 = close_all_positions()
                                log(f"📊 重试结果: 成功 {success2} 笔，失败 {failed2} 笔")
                    else:
                        log("🔍 演练模式: 跳过实际平仓操作")
                        log(f"   将会平仓 {pos_count} 个持仓")
                
                # 完成检查后才重置标志
                if force_check:
                    config['FORCE_RISK_CHECK'] = False
                    log(f"✅ 风险检查完成 (第{force_risk_check_count}次手动触发)")

            # 处理各个持仓...（保持原有逻辑）
            for pos in positions:
                processed += 1
                symbol = pos.symbol
                ticket = pos.ticket

                try:
                    ensure_symbol(symbol)

                    # 检测人工修改
                    if config['MANUAL_MODIFIED_TRACKING']:
                        detect_manual_modification(ticket, pos.sl)

                    # 【修复】盈亏平衡检查
                    if config['BREAKEVEN_ENABLED']:
                        should_apply, reason = should_apply_breakeven(pos)
                        if should_apply:
                            try:
                                breakeven_sl = calculate_breakeven_sl(symbol, pos.type, pos.price_open)
                                
                                if config['DRY_RUN']:
                                    log(f"盈亏平衡演练 · ticket={ticket} · 盈利={pos.profit:.2f} · 将设置SL={fmt_price(symbol, breakeven_sl)}")
                                else:
                                    ok, msg, final_sl, final_tp = send_sltp_with_expand(
                                        ticket=ticket, symbol=symbol, pos_type=pos.type,
                                        sl=breakeven_sl,
                                        tp=(pos.tp if pos.tp else None),
                                        allow_tp_change=False,
                                        locked_tp_value=(pos.tp if pos.tp else None)
                                    )
                                    
                                    if ok:
                                        log(f"盈亏平衡成功 · ticket={ticket} · 盈利={pos.profit:.2f} · SL={fmt_price(symbol, final_sl)}")

                                        # 【强化保护】多重标记确保盈亏平衡保护
                                        update_sl_history(ticket, final_sl)

                                        # 标记1：盈亏平衡应用记录
                                        if config['BREAKEVEN_ONCE_ONLY']:
                                            breakeven_applied.add(ticket)

                                        # 标记2：人工修改保护
                                        manual_modified_positions.add(ticket)

                                        # 标记3：在SL历史中添加特殊标识（用于重启后识别）
                                        if ticket not in position_sl_history:
                                            position_sl_history[ticket] = []
                                        position_sl_history[ticket].append(f"BREAKEVEN_{final_sl}")

                                        log(f"已将 ticket={ticket} 标记为盈亏平衡保护（三重标记）")
                                        log(f"  - 盈亏平衡记录: ✓")
                                        log(f"  - 人工修改保护: ✓")
                                        log(f"  - SL历史标识: ✓")

                                        save_manual_modified_data()
                                        changed += 1
                                        last_action_at[ticket] = now
                                        continue
                                    else:
                                        log(f"盈亏平衡失败 · ticket={ticket} · {msg}")
                            except Exception as e:
                                log(f"盈亏平衡异常 · ticket={ticket} · {e}")

                    # 如果订单被标记为人工修改，跳过常规设置
                    if ticket in manual_modified_positions:
                        skipped += 1
                        continue

                    # 计算目标止损（使用动态方法，传入所有持仓用于账户风险计算）
                    target_sl, sl_method = make_target_sl_dynamic(symbol, pos, positions)

                    # 计算目标止盈
                    target_tp = None
                    if config['TP_ENABLED'] and (not (pos.tp and pos.tp > 0)):
                        try:
                            target_tp = target_tp_for_position_dynamic(symbol, pos.type, pos.price_open)
                        except Exception:
                            target_tp = None

                    need_sl, need_tp = need_process_position(pos, target_sl, target_tp)
                    if not need_sl and not need_tp:
                        skipped += 1
                        continue

                    # 冷却检查
                    last_t = last_action_at.get(ticket, 0.0)
                    if now - last_t < config['COOLDOWN_SECONDS']:
                        skipped += 1
                        continue

                    # 组装提交值
                    new_sl = target_sl if need_sl else (pos.sl if pos.sl else None)
                    new_tp = target_tp if need_tp else None
                    locked_tp_value = (pos.tp if (pos.tp and pos.tp > 0) else None)

                    if config['DRY_RUN']:
                        tail = f" ({sl_method})" if need_sl else ""
                        log(f"演练 · 将设置 SL={fmt_price(symbol, new_sl)} | TP={fmt_price(symbol, new_tp) if need_tp else fmt_price(symbol, locked_tp_value)} · ticket={ticket}{tail}")
                        changed += 1
                        last_action_at[ticket] = now
                        continue

                    ok, msg, final_sl, final_tp = send_sltp_with_expand(
                        ticket=ticket, symbol=symbol, pos_type=pos.type,
                        sl=new_sl,
                        tp=(new_tp if need_tp else locked_tp_value),
                        allow_tp_change=need_tp,
                        locked_tp_value=locked_tp_value
                    )
                    
                    if ok:
                        tail = f" ({sl_method})" if need_sl else ""
                        if "No changes" in msg:
                            tail += " (nochange)"
                        log(f"已更新 · SL={fmt_price(symbol, final_sl)} | TP={fmt_price(symbol, final_tp)} · ticket={ticket}{tail}")
                        
                        if final_sl and need_sl:
                            update_sl_history(ticket, final_sl)
                            save_manual_modified_data()
                        
                        changed += 1
                        last_action_at[ticket] = now
                    else:
                        if msg in ("Freeze zone",) or "No changes" in msg:
                            log(f"未修改 · 已是目标值 · ticket={ticket}")
                        else:
                            log(f"失败 · ticket={ticket} · {msg}")
                            failed += 1

                except Exception as e:
                    log(f"异常 · ticket={ticket} symbol={symbol} · {e}")
                    failed += 1

            loop_count += 1
            if loop_count % max(1, config['PRINT_HEARTBEAT_N']) == 0:
                log(f"💗 心跳 · 扫描持仓={processed} | 修改={changed} | 跳过={skipped} | 失败={failed}")

            time.sleep(config['POLL_INTERVAL'])

        except KeyboardInterrupt:
            log("收到中断信号，准备退出...")
            break
        except Exception as e:
            log(f"主循环异常: {e}")
            time.sleep(config['RELOGIN_BACKOFF_S'])

    mt5.shutdown()
    log("已断开MT5")

def main():
    """主函数"""
    # 初始化配置
    load_config()
    load_manual_modified_data()
    
    # 【新增】检查是否需要重置标记
    reset_breakeven_marks()
    
    log("🚀 启动Enhanced TradeSentry智能交易监控系统")
    log(f"🔧 配置文件: {CONFIG_FILE}")
    
    if config['MARKET_ANALYSIS_ENABLED']:
        log("📈 市场状态分析: 已启用")
    
    if config['SL_MODE'] == 'DYNAMIC':
        log(f"🎯 动态止损: ATR倍数={config['SL_ATR_MULTIPLIER']}, 范围={config['SL_MIN_POINTS']}-{config['SL_MAX_POINTS']}点")

    if config.get('VOLUME_BASED_SL_ENABLED', False):
        rules = config.get('VOLUME_BASED_SL_RULES', [])
        if rules:
            log(f"📊 头寸止损规则: 已启用 (优先级: {config.get('VOLUME_BASED_PRIORITY', 'HIGHEST')})")
            for rule in sorted(rules, key=lambda x: x.get('min_volume', 0), reverse=True):
                min_vol = rule.get('min_volume', 0)
                sl_pips = rule.get('sl_pips', 0)
                log(f"   手数 ≥ {min_vol:.2f} → 止损 {sl_pips} pips")

    if config['RISK_CONTROL_ENABLED']:
        log(f"⚡ 风险控制: 最大亏损限制={config['MAX_TOTAL_LOSS']:.2f} USD")
        early_threshold = config['MAX_TOTAL_LOSS'] * config.get('EARLY_CLOSE_THRESHOLD', 0.90)
        log(f"   提前平仓阈值={early_threshold:.2f} USD ({config.get('EARLY_CLOSE_THRESHOLD', 0.90)*100:.0f}%)")

        if config.get('ACCOUNT_RISK_CONTROL', False):
            max_sl_risk = config['MAX_TOTAL_LOSS'] * config.get('ACCOUNT_RISK_BUFFER', 0.85)
            log(f"🔒 账户风险控制: 已启用")
            log(f"   总SL风险限额={max_sl_risk:.2f} USD ({config.get('ACCOUNT_RISK_BUFFER', 0.85)*100:.0f}%)")
            log(f"   单订单最小风险={config.get('MIN_SL_RISK_PER_ORDER', 5.0):.2f} USD")

    if config['BREAKEVEN_ENABLED']:
        log(f"💰 盈亏平衡: 最小盈利={config['BREAKEVEN_MIN_PROFIT']:.2f} USD")
    
    connect_mt5_blocking()
    try:
        watchdog_loop()
    finally:
        mt5.shutdown()

if __name__ == "__main__":
    import sys
    if sys.version_info < (3, 8):
        print("请使用Python 3.8+")
        sys.exit(1)
    main()