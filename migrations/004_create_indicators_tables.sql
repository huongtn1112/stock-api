-- ============================================================================
-- Migration 004: Create Technical Indicators Tables
-- Date: 2025-10-13
-- Purpose: Store technical indicators with optimized schema for limited resources
-- ============================================================================

-- Table 1: Indicator Configuration (Metadata)
-- Single source of truth for indicator parameters
CREATE TABLE IF NOT EXISTS vni.indicator_config (
    indicator_name VARCHAR(50) PRIMARY KEY,
    display_name VARCHAR(100) NOT NULL,
    category VARCHAR(50) NOT NULL, -- trend, momentum, volatility, volume, support_resistance
    parameters JSONB NOT NULL, -- Flexible parameter storage
    description TEXT,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Table 2: Daily Indicators (Narrow Table - Optimized Storage)
-- One row per symbol per date with all indicators
CREATE TABLE IF NOT EXISTS vni.stock_indicators (
    symbol VARCHAR(10) NOT NULL,
    date DATE NOT NULL,
    
    -- Trend Indicators
    ema_20 DECIMAL(12,2),
    ema_50 DECIMAL(12,2),
    ema_100 DECIMAL(12,2),
    sma_20 DECIMAL(12,2),
    sma_50 DECIMAL(12,2),
    
    -- Momentum Indicators
    rsi_14 DECIMAL(5,2),
    macd DECIMAL(12,4),
    macd_signal DECIMAL(12,4),
    macd_histogram DECIMAL(12,4),
    stoch_k DECIMAL(5,2),
    stoch_d DECIMAL(5,2),
    williams_r DECIMAL(5,2),
    cci_20 DECIMAL(8,2),
    roc_10 DECIMAL(8,2),
    momentum_10 DECIMAL(12,2),
    
    -- Volatility Indicators
    atr_14 DECIMAL(12,4),
    bb_upper DECIMAL(12,2),
    bb_middle DECIMAL(12,2),
    bb_lower DECIMAL(12,2),
    bb_width DECIMAL(8,4),
    keltner_upper DECIMAL(12,2),
    keltner_middle DECIMAL(12,2),
    keltner_lower DECIMAL(12,2),
    donchian_upper DECIMAL(12,2),
    donchian_middle DECIMAL(12,2),
    donchian_lower DECIMAL(12,2),
    rolling_volatility DECIMAL(8,4),
    
    -- Ichimoku
    ichimoku_conv DECIMAL(12,2), -- Tenkan-sen (Conversion Line)
    ichimoku_base DECIMAL(12,2), -- Kijun-sen (Base Line)
    ichimoku_span_a DECIMAL(12,2), -- Senkou Span A
    ichimoku_span_b DECIMAL(12,2), -- Senkou Span B
    
    -- SuperTrend
    supertrend DECIMAL(12,2),
    supertrend_direction INTEGER, -- 1 = bullish, -1 = bearish
    
    -- Volume Indicators
    obv BIGINT,
    vwap DECIMAL(12,2),
    mfi_14 DECIMAL(5,2),
    cmf_20 DECIMAL(5,4),
    pvt BIGINT,
    vpt BIGINT,
    volume_sma_20 BIGINT,
    volume_ratio DECIMAL(6,2),
    
    -- Price/Volume Changes
    price_change DECIMAL(8,2), -- %
    volume_change DECIMAL(8,2), -- %
    
    -- Support/Resistance
    support_level DECIMAL(12,2),
    resistance_level DECIMAL(12,2),
    
    -- ADX Trend Strength
    adx_14 DECIMAL(5,2),
    di_plus DECIMAL(5,2),
    di_minus DECIMAL(5,2),
    
    -- Composite Signals (Calculated from multiple indicators)
    trend_strength DECIMAL(5,2), -- 0-100 score
    signal_strength DECIMAL(5,2), -- 0-100 score
    signal_confidence DECIMAL(5,2), -- 0-100 score
    risk_assessment VARCHAR(20), -- low, medium, high, very_high
    
    -- Metadata
    calculated_at TIMESTAMP DEFAULT NOW(),
    
    -- Primary Key
    PRIMARY KEY (symbol, date)
);

-- Indexes for performance (optimized for queries)
CREATE INDEX IF NOT EXISTS idx_stock_indicators_symbol ON vni.stock_indicators(symbol);
CREATE INDEX IF NOT EXISTS idx_stock_indicators_date ON vni.stock_indicators(date DESC);
CREATE INDEX IF NOT EXISTS idx_stock_indicators_calculated_at ON vni.stock_indicators(calculated_at DESC);

-- Composite indexes for common queries
CREATE INDEX IF NOT EXISTS idx_stock_indicators_symbol_date ON vni.stock_indicators(symbol, date DESC);

-- Table 3: Calculation Log (Audit Trail)
CREATE TABLE IF NOT EXISTS vni.indicator_calculation_log (
    id SERIAL PRIMARY KEY,
    calculation_type VARCHAR(20) NOT NULL, -- 'daily', 'backdate'
    symbols_list TEXT[], -- NULL means all symbols
    date_from DATE,
    date_to DATE,
    total_symbols INTEGER,
    total_records INTEGER,
    success_count INTEGER,
    error_count INTEGER,
    duration_seconds DECIMAL(10,2),
    parameters JSONB,
    status VARCHAR(20), -- 'running', 'completed', 'failed'
    error_message TEXT,
    started_at TIMESTAMP DEFAULT NOW(),
    completed_at TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_calculation_log_started_at ON vni.indicator_calculation_log(started_at DESC);
CREATE INDEX IF NOT EXISTS idx_calculation_log_status ON vni.indicator_calculation_log(status);

-- Insert default indicator configurations
INSERT INTO vni.indicator_config (indicator_name, display_name, category, parameters, description) VALUES
-- Trend Indicators
('ema_20', 'EMA 20', 'trend', '{"length": 20}'::jsonb, 'Exponential Moving Average 20 periods'),
('ema_50', 'EMA 50', 'trend', '{"length": 50}'::jsonb, 'Exponential Moving Average 50 periods'),
('ema_100', 'EMA 100', 'trend', '{"length": 100}'::jsonb, 'Exponential Moving Average 100 periods'),
('sma_20', 'SMA 20', 'trend', '{"length": 20}'::jsonb, 'Simple Moving Average 20 periods'),
('sma_50', 'SMA 50', 'trend', '{"length": 50}'::jsonb, 'Simple Moving Average 50 periods'),

-- Momentum Indicators
('rsi_14', 'RSI 14', 'momentum', '{"length": 14}'::jsonb, 'Relative Strength Index'),
('macd', 'MACD', 'momentum', '{"fast": 12, "slow": 26, "signal": 9}'::jsonb, 'Moving Average Convergence Divergence'),
('stochastic', 'Stochastic', 'momentum', '{"k": 14, "d": 3, "smooth_k": 3}'::jsonb, 'Stochastic Oscillator'),
('williams_r', 'Williams %R', 'momentum', '{"length": 14}'::jsonb, 'Williams Percent Range'),
('cci_20', 'CCI 20', 'momentum', '{"length": 20}'::jsonb, 'Commodity Channel Index'),
('roc_10', 'ROC 10', 'momentum', '{"length": 10}'::jsonb, 'Rate of Change'),
('momentum_10', 'Momentum 10', 'momentum', '{"length": 10}'::jsonb, 'Price Momentum'),

-- Volatility Indicators
('atr_14', 'ATR 14', 'volatility', '{"length": 14}'::jsonb, 'Average True Range'),
('bollinger_bands', 'Bollinger Bands', 'volatility', '{"length": 20, "std": 2}'::jsonb, 'Bollinger Bands'),
('keltner_channel', 'Keltner Channel', 'volatility', '{"length": 20, "scalar": 2}'::jsonb, 'Keltner Channel'),
('donchian', 'Donchian Channel', 'volatility', '{"length": 20}'::jsonb, 'Donchian Channel'),
('rolling_volatility', 'Rolling Volatility', 'volatility', '{"length": 20}'::jsonb, 'Rolling Standard Deviation'),

-- Volume Indicators
('obv', 'OBV', 'volume', '{}'::jsonb, 'On Balance Volume'),
('vwap', 'VWAP', 'volume', '{}'::jsonb, 'Volume Weighted Average Price'),
('mfi_14', 'MFI 14', 'volume', '{"length": 14}'::jsonb, 'Money Flow Index'),
('cmf_20', 'CMF 20', 'volume', '{"length": 20}'::jsonb, 'Chaikin Money Flow'),
('pvt', 'PVT', 'volume', '{}'::jsonb, 'Price Volume Trend'),
('vpt', 'VPT', 'volume', '{}'::jsonb, 'Volume Price Trend'),

-- Ichimoku
('ichimoku', 'Ichimoku Cloud', 'trend', '{"tenkan": 9, "kijun": 26, "senkou": 52}'::jsonb, 'Ichimoku Kinko Hyo'),

-- SuperTrend
('supertrend', 'SuperTrend', 'trend', '{"length": 10, "multiplier": 3}'::jsonb, 'SuperTrend Indicator'),

-- ADX
('adx_14', 'ADX 14', 'trend', '{"length": 14}'::jsonb, 'Average Directional Index'),

-- Support/Resistance
('support_resistance', 'Support/Resistance', 'support_resistance', '{"lookback": 20}'::jsonb, 'Support and Resistance Levels')

ON CONFLICT (indicator_name) DO NOTHING;

-- Comments for documentation
COMMENT ON TABLE vni.indicator_config IS 'Configuration and metadata for technical indicators';
COMMENT ON TABLE vni.stock_indicators IS 'Daily technical indicators for all symbols - optimized narrow table';
COMMENT ON TABLE vni.indicator_calculation_log IS 'Audit log for indicator calculations';

COMMENT ON COLUMN vni.stock_indicators.symbol IS 'Stock symbol from stock_config';
COMMENT ON COLUMN vni.stock_indicators.date IS 'Trading date';
COMMENT ON COLUMN vni.stock_indicators.trend_strength IS 'Composite trend strength score 0-100';
COMMENT ON COLUMN vni.stock_indicators.signal_strength IS 'Composite signal strength score 0-100';
COMMENT ON COLUMN vni.stock_indicators.signal_confidence IS 'Signal confidence score 0-100';
COMMENT ON COLUMN vni.stock_indicators.risk_assessment IS 'Risk level: low, medium, high, very_high';
