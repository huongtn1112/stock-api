-- ============================================================================
-- Migration: 001 - Trading Calendar & Indicator Cache Tables
-- Purpose: Support accurate trading day calculation and fast indicator lookup
-- Date: 2025-11-04
-- Author: CFA + Google Architecture Team
-- ============================================================================

-- ============================================================================
-- 1. TRADING CALENDAR TABLE
-- ============================================================================
-- Purpose: Store Vietnam stock market trading calendar with business day index
-- Principles: Config-driven holidays, efficient date range queries

CREATE TABLE IF NOT EXISTS vni.trading_calendar (
    trade_date DATE PRIMARY KEY,
    business_day_index INTEGER NOT NULL,  -- Sequential trading day index (1, 2, 3...)
    is_trading_day BOOLEAN NOT NULL DEFAULT TRUE,
    day_of_week SMALLINT NOT NULL,  -- 0=Mon, 6=Sun
    is_weekend BOOLEAN NOT NULL DEFAULT FALSE,
    is_holiday BOOLEAN NOT NULL DEFAULT FALSE,
    holiday_name VARCHAR(100),
    is_special_closure BOOLEAN NOT NULL DEFAULT FALSE,
    closure_reason VARCHAR(255),
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

-- Indexes for fast lookups
CREATE INDEX IF NOT EXISTS idx_trading_calendar_biz_day 
    ON vni.trading_calendar(business_day_index);
CREATE INDEX IF NOT EXISTS idx_trading_calendar_is_trading 
    ON vni.trading_calendar(is_trading_day) WHERE is_trading_day = TRUE;
CREATE INDEX IF NOT EXISTS idx_trading_calendar_date_range 
    ON vni.trading_calendar(trade_date, is_trading_day);

-- Comments
COMMENT ON TABLE vni.trading_calendar IS 'Vietnam stock market trading calendar with business day indexing';
COMMENT ON COLUMN vni.trading_calendar.business_day_index IS 'Sequential index of trading days (excludes weekends/holidays)';
COMMENT ON COLUMN vni.trading_calendar.is_trading_day IS 'TRUE if market is open for trading';


-- ============================================================================
-- 2. INDICATOR CACHE TABLE
-- ============================================================================
-- Purpose: Precomputed indicators with TTL for fast API response
-- Principles: Vertical storage, TTL-based invalidation, indexed for performance

CREATE TABLE IF NOT EXISTS vni.indicator_cache (
    id BIGSERIAL PRIMARY KEY,
    symbol VARCHAR(10) NOT NULL,
    trade_date DATE NOT NULL,
    indicator_name VARCHAR(50) NOT NULL,
    value_numeric DECIMAL(18, 6),
    value_text VARCHAR(100),
    
    -- Metadata
    calculation_version VARCHAR(20) NOT NULL DEFAULT 'v1.0',  -- Track calculation changes
    computed_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    expires_at TIMESTAMP WITH TIME ZONE,  -- TTL for cache invalidation
    
    -- Audit
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    
    -- Unique constraint: one value per symbol/date/indicator
    CONSTRAINT uq_indicator_cache_symbol_date_indicator 
        UNIQUE (symbol, trade_date, indicator_name)
);

-- Indexes for fast queries
CREATE INDEX IF NOT EXISTS idx_indicator_cache_symbol_date 
    ON vni.indicator_cache(symbol, trade_date);
CREATE INDEX IF NOT EXISTS idx_indicator_cache_symbol_indicator 
    ON vni.indicator_cache(symbol, indicator_name);
CREATE INDEX IF NOT EXISTS idx_indicator_cache_expires 
    ON vni.indicator_cache(expires_at) WHERE expires_at IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_indicator_cache_indicator_date 
    ON vni.indicator_cache(indicator_name, trade_date);

-- Composite index for common query pattern
CREATE INDEX IF NOT EXISTS idx_indicator_cache_lookup 
    ON vni.indicator_cache(symbol, trade_date, indicator_name, expires_at);

-- Comments
COMMENT ON TABLE vni.indicator_cache IS 'Precomputed technical indicators with TTL-based caching';
COMMENT ON COLUMN vni.indicator_cache.expires_at IS 'Cache expiration time (NULL = never expires)';
COMMENT ON COLUMN vni.indicator_cache.calculation_version IS 'Version of calculation formula (for migration tracking)';


-- ============================================================================
-- 3. HOLIDAY CONFIGURATION TABLE
-- ============================================================================
-- Purpose: Configurable holiday management (alternative to hardcoded)
-- Principles: Config-driven, easy to update without code changes

CREATE TABLE IF NOT EXISTS vni.market_holidays (
    holiday_date DATE PRIMARY KEY,
    holiday_name VARCHAR(100) NOT NULL,
    holiday_type VARCHAR(50) NOT NULL,  -- 'PUBLIC', 'TET', 'SPECIAL', 'COMPENSATORY'
    is_recurring BOOLEAN NOT NULL DEFAULT FALSE,
    recurrence_pattern VARCHAR(50),  -- e.g., 'ANNUAL_01_01' for New Year
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

-- Index
CREATE INDEX IF NOT EXISTS idx_market_holidays_type 
    ON vni.market_holidays(holiday_type);

-- Comments
COMMENT ON TABLE vni.market_holidays IS 'Configurable Vietnam market holidays';
COMMENT ON COLUMN vni.market_holidays.recurrence_pattern IS 'Pattern for auto-generating recurring holidays';


-- ============================================================================
-- 4. POPULATE INITIAL DATA
-- ============================================================================

-- Insert known holidays (2025-2030) from trading_calendar.py
INSERT INTO vni.market_holidays (holiday_date, holiday_name, holiday_type) VALUES
    -- 2025
    ('2025-01-01', 'New Year', 'PUBLIC'),
    ('2025-01-27', 'Tết Eve', 'TET'),
    ('2025-01-28', 'Tết Day 1', 'TET'),
    ('2025-01-29', 'Tết Day 2', 'TET'),
    ('2025-01-30', 'Tết Day 3', 'TET'),
    ('2025-01-31', 'Tết Day 4', 'TET'),
    ('2025-02-01', 'Tết Day 5', 'TET'),
    ('2025-02-02', 'Tết Day 6', 'TET'),
    ('2025-04-17', 'Giỗ Tổ Hùng Vương', 'PUBLIC'),
    ('2025-04-30', 'Liberation Day', 'PUBLIC'),
    ('2025-05-01', 'Labor Day', 'PUBLIC'),
    ('2025-09-02', 'National Day', 'PUBLIC'),
    
    -- 2026
    ('2026-01-01', 'New Year', 'PUBLIC'),
    ('2026-02-16', 'Tết Eve', 'TET'),
    ('2026-02-17', 'Tết Day 1', 'TET'),
    ('2026-02-18', 'Tết Day 2', 'TET'),
    ('2026-02-19', 'Tết Day 3', 'TET'),
    ('2026-02-20', 'Tết Day 4', 'TET'),
    ('2026-02-21', 'Tết Day 5', 'TET'),
    ('2026-02-22', 'Tết Day 6', 'TET'),
    ('2026-04-06', 'Giỗ Tổ Hùng Vương', 'PUBLIC'),
    ('2026-04-30', 'Liberation Day', 'PUBLIC'),
    ('2026-05-01', 'Labor Day', 'PUBLIC'),
    ('2026-09-07', 'National Day', 'PUBLIC')
ON CONFLICT (holiday_date) DO NOTHING;


-- ============================================================================
-- 5. HELPER FUNCTIONS
-- ============================================================================

-- Function: Check if date is trading day
CREATE OR REPLACE FUNCTION vni.is_trading_day(check_date DATE) 
RETURNS BOOLEAN AS $$
BEGIN
    RETURN EXISTS (
        SELECT 1 FROM vni.trading_calendar 
        WHERE trade_date = check_date AND is_trading_day = TRUE
    );
END;
$$ LANGUAGE plpgsql IMMUTABLE;

COMMENT ON FUNCTION vni.is_trading_day IS 'Check if given date is a trading day';


-- Function: Get next trading day
CREATE OR REPLACE FUNCTION vni.next_trading_day(from_date DATE) 
RETURNS DATE AS $$
BEGIN
    RETURN (
        SELECT trade_date 
        FROM vni.trading_calendar 
        WHERE trade_date > from_date 
          AND is_trading_day = TRUE 
        ORDER BY trade_date ASC 
        LIMIT 1
    );
END;
$$ LANGUAGE plpgsql STABLE;

COMMENT ON FUNCTION vni.next_trading_day IS 'Get next trading day after given date';


-- Function: Get previous trading day
CREATE OR REPLACE FUNCTION vni.prev_trading_day(from_date DATE) 
RETURNS DATE AS $$
BEGIN
    RETURN (
        SELECT trade_date 
        FROM vni.trading_calendar 
        WHERE trade_date < from_date 
          AND is_trading_day = TRUE 
        ORDER BY trade_date DESC 
        LIMIT 1
    );
END;
$$ LANGUAGE plpgsql STABLE;

COMMENT ON FUNCTION vni.prev_trading_day IS 'Get previous trading day before given date';


-- ============================================================================
-- 6. CLEANUP OLD CACHE (Optional Maintenance Function)
-- ============================================================================

-- Function: Clean expired indicator cache
CREATE OR REPLACE FUNCTION vni.cleanup_expired_cache() 
RETURNS INTEGER AS $$
DECLARE
    deleted_count INTEGER;
BEGIN
    DELETE FROM vni.indicator_cache 
    WHERE expires_at IS NOT NULL 
      AND expires_at < NOW();
    
    GET DIAGNOSTICS deleted_count = ROW_COUNT;
    RETURN deleted_count;
END;
$$ LANGUAGE plpgsql;

COMMENT ON FUNCTION vni.cleanup_expired_cache IS 'Delete expired indicator cache entries';


-- ============================================================================
-- 7. GRANTS (Adjust based on your user setup)
-- ============================================================================

-- Grant permissions to app user
-- GRANT SELECT, INSERT, UPDATE, DELETE ON vni.trading_calendar TO app;
-- GRANT SELECT, INSERT, UPDATE, DELETE ON vni.indicator_cache TO app;
-- GRANT SELECT, INSERT, UPDATE ON vni.market_holidays TO app;
-- GRANT USAGE, SELECT ON SEQUENCE vni.indicator_cache_id_seq TO app;


-- ============================================================================
-- MIGRATION COMPLETE
-- ============================================================================
-- Next steps:
-- 1. Run populate_trading_calendar.py to fill trading_calendar table
-- 2. Update indicator_service.py to use indicator_cache
-- 3. Update trading_calendar.py service to query from DB
-- ============================================================================
