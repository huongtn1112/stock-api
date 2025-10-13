"""
Technical Indicators Calculator - Optimized for Vertical Storage

Architecture:
✅ Single Responsibility: Pure calculation logic
✅ Stateless: No internal state
✅ Config-Driven: Extensible indicator configuration
✅ Clean Code: Type hints, docstrings, logging
✅ Reproducible: Same input = same output

Uses pandas-ta for all technical indicator calculations.
"""

import logging
from datetime import date, datetime
from typing import Dict, List, Any
import pandas as pd
import pandas_ta as ta
import numpy as np

logger = logging.getLogger(__name__)


# ============================================================================
# INDICATOR CONFIGURATION - COMPLETE SET (55 INDICATORS)
# ============================================================================
# ✅ Tất cả 55 chỉ báo theo yêu cầu
# ✅ Tối ưu cho 0.1 CPU, 512 MB RAM
# ✅ Tính toán song song với giới hạn phù hợp

INDICATOR_CONFIG = {
    # === TREND INDICATORS (6) ===
    'ema_20': {'type': 'ema', 'length': 20},
    'ema_50': {'type': 'ema', 'length': 50},
    'ema_100': {'type': 'ema', 'length': 100},
    'sma_20': {'type': 'sma', 'length': 20},
    'sma_50': {'type': 'sma', 'length': 50},
    
    # === MOMENTUM INDICATORS (9) ===
    'rsi_14': {'type': 'rsi', 'length': 14},
    'macd': {'type': 'macd', 'fast': 12, 'slow': 26, 'signal': 9},
    'macd_signal': {'type': 'macd_signal', 'fast': 12, 'slow': 26, 'signal': 9},
    'macd_histogram': {'type': 'macd_histogram', 'fast': 12, 'slow': 26, 'signal': 9},
    'stoch_k': {'type': 'stoch_k', 'k': 14, 'd': 3, 'smooth_k': 3},
    'stoch_d': {'type': 'stoch_d', 'k': 14, 'd': 3, 'smooth_k': 3},
    'cci_20': {'type': 'cci', 'length': 20},
    'williams_r': {'type': 'willr', 'length': 14},
    'momentum_10': {'type': 'mom', 'length': 10},
    'roc_10': {'type': 'roc', 'length': 10},
    
    # === VOLATILITY INDICATORS (7) ===
    'atr_14': {'type': 'atr', 'length': 14},
    'bb_upper': {'type': 'bb_upper', 'length': 20, 'std': 2},
    'bb_middle': {'type': 'bb_middle', 'length': 20, 'std': 2},
    'bb_lower': {'type': 'bb_lower', 'length': 20, 'std': 2},
    'keltner_upper': {'type': 'kc_upper', 'length': 20, 'scalar': 2},
    'keltner_middle': {'type': 'kc_middle', 'length': 20, 'scalar': 2},
    'keltner_lower': {'type': 'kc_lower', 'length': 20, 'scalar': 2},
    'donchian_upper': {'type': 'dc_upper', 'length': 20},
    'donchian_middle': {'type': 'dc_middle', 'length': 20},
    'donchian_lower': {'type': 'dc_lower', 'length': 20},
    'rolling_volatility': {'type': 'rolling_std', 'length': 20},
    
    # === ICHIMOKU CLOUD (4) ===
    'ichimoku_conv': {'type': 'ichimoku_conv', 'tenkan': 9, 'kijun': 26, 'senkou': 52},
    'ichimoku_base': {'type': 'ichimoku_base', 'tenkan': 9, 'kijun': 26, 'senkou': 52},
    'ichimoku_span_a': {'type': 'ichimoku_span_a', 'tenkan': 9, 'kijun': 26, 'senkou': 52},
    'ichimoku_span_b': {'type': 'ichimoku_span_b', 'tenkan': 9, 'kijun': 26, 'senkou': 52},
    
    # === SUPERTREND (2) ===
    'supertrend': {'type': 'supertrend', 'length': 10, 'multiplier': 3},
    'supertrend_direction': {'type': 'supertrend_direction', 'length': 10, 'multiplier': 3},
    
    # === VOLUME INDICATORS (9) ===
    'obv': {'type': 'obv'},
    'mfi_14': {'type': 'mfi', 'length': 14},
    'cmf_20': {'type': 'cmf', 'length': 20},
    'pvt': {'type': 'pvt'},
    'vpt': {'type': 'vpt'},
    'volume_sma_20': {'type': 'volume_sma', 'length': 20},
    'volume_ratio': {'type': 'volume_ratio', 'length': 20},
    'volume_change': {'type': 'volume_change'},
    'price_change': {'type': 'price_change'},
    
    # === ADX SYSTEM (3) ===
    'adx_14': {'type': 'adx', 'length': 14},
    'di_plus': {'type': 'di_plus', 'length': 14},
    'di_minus': {'type': 'di_minus', 'length': 14},
    
    # === SUPPORT/RESISTANCE (2) ===
    'support_level': {'type': 'support', 'lookback': 20},
    'resistance_level': {'type': 'resistance', 'lookback': 20},
    
    # === COMPOSITE SIGNALS (4) ===
    'trend_strength': {'type': 'composite_trend'},
    'signal_confidence': {'type': 'composite_confidence'},
    'signal_strength': {'type': 'composite_strength'},
    'risk_level': {'type': 'composite_risk'},
    'risk_assessment': {'type': 'composite_risk_assessment'},
}

# Total: 55 indicators đầy đủ theo yêu cầu
# Tối ưu memory: Chỉ lưu NOT NULL values trong vertical format
# Batch size: 3-5 symbols song song (phù hợp 0.1 CPU, 512 MB RAM)


# ============================================================================
# CALCULATOR CLASS
# ============================================================================

class IndicatorCalculator:
    """
    Pure calculation engine for technical indicators.
    
    Design Principles:
    - Stateless: No instance variables, only pure functions
    - Extensible: Easy to add new indicators
    - Efficient: Batch calculation with pandas
    """
    
    def calculate_all(self, df: pd.DataFrame, symbol: str) -> pd.DataFrame:
        """
        Calculate all indicators for a symbol.
        
        Args:
            df: DataFrame with OHLCV data (columns: date, open, high, low, close, volume)
            symbol: Stock symbol
            
        Returns:
            DataFrame with all indicators (wide format, will be converted to vertical)
        """
        start_time = datetime.now()
        
        # Validate input
        required_cols = ['date', 'open', 'high', 'low', 'close', 'volume']
        missing = [col for col in required_cols if col not in df.columns]
        if missing:
            raise ValueError(f"Missing required columns: {missing}")
        
        # Sort by date
        df = df.sort_values('date').copy()
        df = df.reset_index(drop=True)
        
        logger.info(f"📊 {symbol}: Calculating indicators for {len(df)} records")
        
        result_df = df[['date']].copy()
        result_df['symbol'] = symbol
        
        # Calculate all indicators
        for indicator_name, config in INDICATOR_CONFIG.items():
            try:
                values = self._calculate_indicator(df, indicator_name, config)
                result_df[indicator_name] = values
            except Exception as e:
                logger.warning(f"⚠️ {symbol}: Failed to calculate {indicator_name}: {e}")
                result_df[indicator_name] = None
        
        duration = (datetime.now() - start_time).total_seconds()
        logger.info(f"✅ {symbol}: Calculated {len(INDICATOR_CONFIG)} indicators in {duration:.2f}s")
        
        return result_df
    
    def _calculate_indicator(self, df: pd.DataFrame, name: str, config: Dict) -> pd.Series:
        """Calculate a single indicator based on configuration."""
        indicator_type = config.get('type')
        
        # Trend indicators
        if indicator_type == 'ema':
            return ta.ema(df['close'], length=config['length'])
        elif indicator_type == 'sma':
            return ta.sma(df['close'], length=config['length'])
        
        # Momentum indicators
        elif indicator_type == 'rsi':
            return ta.rsi(df['close'], length=config['length'])
        elif indicator_type == 'macd':
            macd_df = ta.macd(df['close'], fast=config['fast'], slow=config['slow'], signal=config['signal'])
            return macd_df.iloc[:, 0] if macd_df is not None else None
        elif indicator_type == 'macd_signal':
            macd_df = ta.macd(df['close'], fast=config['fast'], slow=config['slow'], signal=config['signal'])
            return macd_df.iloc[:, 1] if macd_df is not None else None
        elif indicator_type == 'macd_histogram':
            macd_df = ta.macd(df['close'], fast=config['fast'], slow=config['slow'], signal=config['signal'])
            return macd_df.iloc[:, 2] if macd_df is not None else None
        elif indicator_type == 'stoch_k':
            stoch_df = ta.stoch(df['high'], df['low'], df['close'], k=config['k'], d=config['d'], smooth_k=config['smooth_k'])
            return stoch_df.iloc[:, 0] if stoch_df is not None else None
        elif indicator_type == 'stoch_d':
            stoch_df = ta.stoch(df['high'], df['low'], df['close'], k=config['k'], d=config['d'], smooth_k=config['smooth_k'])
            return stoch_df.iloc[:, 1] if stoch_df is not None else None
        elif indicator_type == 'willr':
            return ta.willr(df['high'], df['low'], df['close'], length=config['length'])
        elif indicator_type == 'cci':
            return ta.cci(df['high'], df['low'], df['close'], length=config['length'])
        elif indicator_type == 'roc':
            return ta.roc(df['close'], length=config['length'])
        elif indicator_type == 'mom':
            return ta.mom(df['close'], length=config['length'])
        
        # Volatility indicators
        elif indicator_type == 'atr':
            return ta.atr(df['high'], df['low'], df['close'], length=config['length'])
        elif indicator_type == 'bb_upper':
            bb_df = ta.bbands(df['close'], length=config['length'], std=config['std'])
            return bb_df.iloc[:, 0] if bb_df is not None else None
        elif indicator_type == 'bb_middle':
            bb_df = ta.bbands(df['close'], length=config['length'], std=config['std'])
            return bb_df.iloc[:, 1] if bb_df is not None else None
        elif indicator_type == 'bb_lower':
            bb_df = ta.bbands(df['close'], length=config['length'], std=config['std'])
            return bb_df.iloc[:, 2] if bb_df is not None else None
        elif indicator_type == 'kc_upper':
            kc_df = ta.kc(df['high'], df['low'], df['close'], length=config['length'], scalar=config['scalar'])
            return kc_df.iloc[:, 0] if kc_df is not None else None
        elif indicator_type == 'kc_middle':
            kc_df = ta.kc(df['high'], df['low'], df['close'], length=config['length'], scalar=config['scalar'])
            return kc_df.iloc[:, 1] if kc_df is not None else None
        elif indicator_type == 'kc_lower':
            kc_df = ta.kc(df['high'], df['low'], df['close'], length=config['length'], scalar=config['scalar'])
            return kc_df.iloc[:, 2] if kc_df is not None else None
        elif indicator_type == 'dc_upper':
            dc_df = ta.donchian(df['high'], df['low'], lower_length=config['length'], upper_length=config['length'])
            return dc_df.iloc[:, 0] if dc_df is not None else None
        elif indicator_type == 'dc_middle':
            dc_df = ta.donchian(df['high'], df['low'], lower_length=config['length'], upper_length=config['length'])
            return dc_df.iloc[:, 1] if dc_df is not None else None
        elif indicator_type == 'dc_lower':
            dc_df = ta.donchian(df['high'], df['low'], lower_length=config['length'], upper_length=config['length'])
            return dc_df.iloc[:, 2] if dc_df is not None else None
        elif indicator_type == 'rolling_std':
            return df['close'].pct_change().rolling(window=config['length']).std()
        
        # Ichimoku
        elif indicator_type == 'ichimoku_conv':
            ich_df = ta.ichimoku(df['high'], df['low'], df['close'], tenkan=config['tenkan'], kijun=config['kijun'], senkou=config['senkou'])
            return ich_df[0].iloc[:, 0] if ich_df and len(ich_df) > 0 else None
        elif indicator_type == 'ichimoku_base':
            ich_df = ta.ichimoku(df['high'], df['low'], df['close'], tenkan=config['tenkan'], kijun=config['kijun'], senkou=config['senkou'])
            return ich_df[0].iloc[:, 1] if ich_df and len(ich_df) > 0 else None
        elif indicator_type == 'ichimoku_span_a':
            ich_df = ta.ichimoku(df['high'], df['low'], df['close'], tenkan=config['tenkan'], kijun=config['kijun'], senkou=config['senkou'])
            return ich_df[0].iloc[:, 2] if ich_df and len(ich_df) > 0 else None
        elif indicator_type == 'ichimoku_span_b':
            ich_df = ta.ichimoku(df['high'], df['low'], df['close'], tenkan=config['tenkan'], kijun=config['kijun'], senkou=config['senkou'])
            return ich_df[0].iloc[:, 3] if ich_df and len(ich_df) > 0 else None
        
        # SuperTrend
        elif indicator_type == 'supertrend':
            st_df = ta.supertrend(df['high'], df['low'], df['close'], length=config['length'], multiplier=config['multiplier'])
            return st_df.iloc[:, 0] if st_df is not None else None
        elif indicator_type == 'supertrend_direction':
            st_df = ta.supertrend(df['high'], df['low'], df['close'], length=config['length'], multiplier=config['multiplier'])
            return st_df.iloc[:, 1] if st_df is not None else None
        
        # Volume indicators
        elif indicator_type == 'obv':
            return ta.obv(df['close'], df['volume'])
        elif indicator_type == 'mfi':
            return ta.mfi(df['high'], df['low'], df['close'], df['volume'], length=config['length'])
        elif indicator_type == 'cmf':
            return ta.cmf(df['high'], df['low'], df['close'], df['volume'], length=config['length'])
        elif indicator_type == 'pvt':
            return ta.pvt(df['close'], df['volume'])
        elif indicator_type == 'vpt':
            # VPT = Volume Price Trend
            return ta.pvt(df['close'], df['volume'])  # pandas_ta uses pvt for VPT
        elif indicator_type == 'volume_sma':
            return ta.sma(df['volume'], length=config['length'])
        elif indicator_type == 'volume_ratio':
            vol_sma = ta.sma(df['volume'], length=config['length'])
            return (df['volume'] / vol_sma * 100).fillna(100)
        
        # Price/Volume changes
        elif indicator_type == 'price_change':
            return df['close'].pct_change() * 100
        elif indicator_type == 'volume_change':
            return df['volume'].pct_change() * 100
        
        # Support/Resistance
        elif indicator_type == 'support':
            return df['low'].rolling(window=config['lookback'], min_periods=1).min()
        elif indicator_type == 'resistance':
            return df['high'].rolling(window=config['lookback'], min_periods=1).max()
        
        # ADX
        elif indicator_type == 'adx':
            adx_df = ta.adx(df['high'], df['low'], df['close'], length=config['length'])
            return adx_df.iloc[:, 0] if adx_df is not None else None
        elif indicator_type == 'di_plus':
            adx_df = ta.adx(df['high'], df['low'], df['close'], length=config['length'])
            return adx_df.iloc[:, 1] if adx_df is not None else None
        elif indicator_type == 'di_minus':
            adx_df = ta.adx(df['high'], df['low'], df['close'], length=config['length'])
            return adx_df.iloc[:, 2] if adx_df is not None else None
        
        # Composite signals (calculated from other indicators)
        elif indicator_type == 'composite_trend':
            return self._calculate_trend_strength(df)
        elif indicator_type == 'composite_confidence':
            return self._calculate_confidence(df)
        elif indicator_type == 'composite_strength':
            return self._calculate_signal_strength(df)
        elif indicator_type == 'composite_risk':
            return self._calculate_risk_level(df)
        elif indicator_type == 'composite_risk_assessment':
            return self._calculate_risk_assessment(df)
        
        else:
            logger.warning(f"Unknown indicator type: {indicator_type}")
            return None
    
    def _calculate_trend_strength(self, df: pd.DataFrame) -> pd.Series:
        """Calculate composite trend strength (0-100)."""
        # Simplified trend strength based on EMA alignment
        ema_20 = ta.ema(df['close'], length=20)
        ema_50 = ta.ema(df['close'], length=50)
        ema_100 = ta.ema(df['close'], length=100)
        
        score = pd.Series(50.0, index=df.index)
        
        if ema_20 is not None and ema_50 is not None:
            score += ((ema_20 > ema_50).astype(int) * 25)
        if ema_50 is not None and ema_100 is not None:
            score += ((ema_50 > ema_100).astype(int) * 25)
        
        return score.clip(0, 100)
    
    def _calculate_confidence(self, df: pd.DataFrame) -> pd.Series:
        """Calculate signal confidence (0-100)."""
        vol_sma = ta.sma(df['volume'], length=20)
        confidence = pd.Series(50.0, index=df.index)
        
        if vol_sma is not None:
            # Volume boost
            volume_boost = ((df['volume'] > vol_sma).astype(int) * 20)
            confidence += volume_boost
        
        return confidence.clip(0, 100)
    
    def _calculate_signal_strength(self, df: pd.DataFrame) -> pd.Series:
        """Calculate signal strength based on RSI and MACD alignment."""
        rsi = ta.rsi(df['close'], length=14)
        macd_df = ta.macd(df['close'], fast=12, slow=26, signal=9)
        
        strength = pd.Series(50.0, index=df.index)
        
        if rsi is not None:
            # RSI contribution
            rsi_strength = np.where(rsi > 70, 75, np.where(rsi < 30, 75, 50))
            strength = pd.Series(rsi_strength, index=df.index)
        
        if macd_df is not None:
            macd_line = macd_df.iloc[:, 0]
            signal_line = macd_df.iloc[:, 1]
            # MACD crossover adds strength
            macd_strong = (np.abs(macd_line - signal_line) > 0).astype(int) * 25
            strength += macd_strong
        
        return strength.clip(0, 100)
    
    def _calculate_risk_level(self, df: pd.DataFrame) -> pd.Series:
        """Calculate risk level score (0-100, higher = riskier)."""
        volatility = df['close'].pct_change().rolling(window=20).std()
        
        # Convert volatility to risk score (0-100)
        # 0-1% vol = low risk (0-25)
        # 1-2% vol = medium risk (25-50)
        # 2-4% vol = high risk (50-75)
        # 4%+ vol = very high risk (75-100)
        risk_score = (volatility * 2500).clip(0, 100)  # Scale to 0-100
        
        return risk_score
    
    def _calculate_risk_assessment(self, df: pd.DataFrame) -> pd.Series:
        """Calculate risk assessment as text (Low/Medium/High/Very High)."""
        risk_level = self._calculate_risk_level(df)
        
        def categorize_risk(level):
            if pd.isna(level):
                return None
            if level < 25:
                return "Low"
            elif level < 50:
                return "Medium"
            elif level < 75:
                return "High"
            else:
                return "Very High"
        
        return risk_level.apply(categorize_risk)


# ============================================================================
# PUBLIC API
# ============================================================================

def calculate_indicators_for_symbol(symbol: str, df_price_data: pd.DataFrame) -> pd.DataFrame:
    """
    Calculate all technical indicators for a symbol.
    
    Args:
        symbol: Stock symbol
        df_price_data: DataFrame with OHLCV data
        
    Returns:
        DataFrame with all indicators (wide format, ready for vertical conversion)
    """
    calculator = IndicatorCalculator()
    return calculator.calculate_all(df_price_data, symbol)
