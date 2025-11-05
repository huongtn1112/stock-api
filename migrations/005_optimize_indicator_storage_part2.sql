-- ============================================================================
-- Migration 005 Part 2: Create Optimized Values Table and Migrate Data
-- ============================================================================

-- ---------------------------------------------------------------------------
-- 2.4: Optimized Indicator Values Table (Normalized)
-- ---------------------------------------------------------------------------
DROP TABLE IF EXISTS vni.indicator_values_v2 CASCADE;

CREATE TABLE vni.indicator_values_v2 (
  id BIGSERIAL PRIMARY KEY,
  symbol_id SMALLINT NOT NULL,
  indicator_id SMALLINT NOT NULL,
  date DATE NOT NULL,
  value_numeric NUMERIC(18,6),
  calculated_at TIMESTAMP NOT NULL DEFAULT NOW(),
  
  -- Foreign Keys
  CONSTRAINT fk_indicator_values_symbol 
    FOREIGN KEY (symbol_id) REFERENCES vni.dim_symbols(symbol_id) ON DELETE CASCADE,
  CONSTRAINT fk_indicator_values_indicator 
    FOREIGN KEY (indicator_id) REFERENCES vni.indicator_config_v2(indicator_id) ON DELETE CASCADE,
  
  -- Unique Constraint
  CONSTRAINT uq_indicator_values_v2 UNIQUE (symbol_id, indicator_id, date),
  
  -- Check Constraints
  CONSTRAINT chk_valid_date CHECK (date <= CURRENT_DATE),
  CONSTRAINT chk_calculated_at CHECK (calculated_at <= NOW() + INTERVAL '1 hour')
);

-- ---------------------------------------------------------------------------
-- 2.5: Indexes for Optimized Performance
-- ---------------------------------------------------------------------------

-- Primary query patterns: symbol+date range, indicator+date range
CREATE INDEX idx_ind_values_v2_symbol_date 
  ON vni.indicator_values_v2(symbol_id, date DESC);

CREATE INDEX idx_ind_values_v2_indicator_date 
  ON vni.indicator_values_v2(indicator_id, date DESC);

-- For joining back to get symbol codes
CREATE INDEX idx_ind_values_v2_date_symbol 
  ON vni.indicator_values_v2(date DESC, symbol_id);

-- For specific indicator queries
CREATE INDEX idx_ind_values_v2_indicator_symbol 
  ON vni.indicator_values_v2(indicator_id, symbol_id);

-- Partial index for recent data (hot data, last 90 days)
-- Note: PostgreSQL requires immutable functions in WHERE clause
-- Using literal date instead of CURRENT_DATE
CREATE INDEX idx_ind_values_v2_recent 
  ON vni.indicator_values_v2(symbol_id, indicator_id, date DESC)
  WHERE date >= '2024-08-07'::date;  -- Will be updated periodically

-- Log
DO $$ 
BEGIN
  RAISE NOTICE 'Optimized table created with 5 indexes';
END $$;

-- ============================================================================
-- PHASE 3: DATA MIGRATION
-- ============================================================================

-- ---------------------------------------------------------------------------
-- 3.1: Migrate Data to New Schema
-- ---------------------------------------------------------------------------

-- Migrate indicator values (this may take 5-10 minutes for 232k rows)
INSERT INTO vni.indicator_values_v2 
  (symbol_id, indicator_id, date, value_numeric, calculated_at)
SELECT 
  ds.symbol_id,
  ic.indicator_id,
  iv.date,
  iv.value_numeric,
  iv.calculated_at
FROM vni.indicator_values iv
INNER JOIN vni.dim_symbols ds ON iv.symbol = ds.symbol_code
INNER JOIN vni.indicator_config_v2 ic ON iv.indicator_name = ic.indicator_code
WHERE iv.value_numeric IS NOT NULL  -- Skip NULL values
ON CONFLICT (symbol_id, indicator_id, date) DO UPDATE SET
  value_numeric = EXCLUDED.value_numeric,
  calculated_at = EXCLUDED.calculated_at;

-- Log migration result
DO $$ 
DECLARE
  old_count BIGINT;
  new_count BIGINT;
  null_count BIGINT;
BEGIN
  SELECT COUNT(*) INTO old_count FROM vni.indicator_values;
  SELECT COUNT(*) INTO new_count FROM vni.indicator_values_v2;
  SELECT COUNT(*) INTO null_count FROM vni.indicator_values WHERE value_numeric IS NULL;
  
  RAISE NOTICE '=================================================';
  RAISE NOTICE 'Data Migration Complete';
  RAISE NOTICE '=================================================';
  RAISE NOTICE 'Old table rows: %', old_count;
  RAISE NOTICE 'New table rows: %', new_count;
  RAISE NOTICE 'Null values skipped: %', null_count;
  RAISE NOTICE 'Migration success rate: %%%', ROUND((new_count::numeric / old_count::numeric) * 100, 2);
END $$;

-- ---------------------------------------------------------------------------
-- 3.2: Validate Data Migration
-- ---------------------------------------------------------------------------

-- Check for orphaned records (should be 0)
DO $$
DECLARE
  orphaned_symbols INT;
  orphaned_indicators INT;
BEGIN
  -- Check symbols not in new schema
  SELECT COUNT(DISTINCT iv.symbol) INTO orphaned_symbols
  FROM vni.indicator_values iv
  LEFT JOIN vni.dim_symbols ds ON iv.symbol = ds.symbol_code
  WHERE ds.symbol_id IS NULL;
  
  -- Check indicators not in new schema
  SELECT COUNT(DISTINCT iv.indicator_name) INTO orphaned_indicators
  FROM vni.indicator_values iv
  LEFT JOIN vni.indicator_config_v2 ic ON iv.indicator_name = ic.indicator_code
  WHERE ic.indicator_id IS NULL;
  
  IF orphaned_symbols > 0 THEN
    RAISE WARNING 'Found % symbols in old table not in new schema', orphaned_symbols;
  END IF;
  
  IF orphaned_indicators > 0 THEN
    RAISE WARNING 'Found % indicators in old table not in new schema', orphaned_indicators;
  END IF;
  
  IF orphaned_symbols = 0 AND orphaned_indicators = 0 THEN
    RAISE NOTICE 'Validation passed: No orphaned records';
  END IF;
END $$;

-- ============================================================================
-- PHASE 4: CREATE COMPATIBILITY LAYER (VIEWS)
-- ============================================================================

-- ---------------------------------------------------------------------------
-- 4.1: View to Maintain Backward Compatibility
-- ---------------------------------------------------------------------------

-- This view mimics the old table structure for existing queries
CREATE OR REPLACE VIEW vni.v_indicator_values AS
SELECT 
  iv.id,
  ds.symbol_code AS symbol,
  iv.date,
  ic.indicator_code AS indicator_name,
  iv.value_numeric,
  NULL::VARCHAR(50) AS value_text,  -- Always NULL in new schema
  iv.calculated_at,
  ic.category,
  ic.indicator_name AS display_name,
  ic.data_type
FROM vni.indicator_values_v2 iv
INNER JOIN vni.dim_symbols ds ON iv.symbol_id = ds.symbol_id
INNER JOIN vni.indicator_config_v2 ic ON iv.indicator_id = ic.indicator_id;

-- Grant access
GRANT SELECT ON vni.v_indicator_values TO PUBLIC;

-- ---------------------------------------------------------------------------
-- 4.2: Materialized View for Fast Dashboard Queries (Last 90 Days)
-- ---------------------------------------------------------------------------

CREATE MATERIALIZED VIEW IF NOT EXISTS vni.mv_indicator_dashboard AS
SELECT 
  ds.symbol_code AS symbol,
  iv.date,
  -- Trend Indicators
  MAX(CASE WHEN ic.indicator_code = 'ema_20' THEN iv.value_numeric END) AS ema_20,
  MAX(CASE WHEN ic.indicator_code = 'ema_50' THEN iv.value_numeric END) AS ema_50,
  MAX(CASE WHEN ic.indicator_code = 'sma_20' THEN iv.value_numeric END) AS sma_20,
  
  -- Momentum Indicators
  MAX(CASE WHEN ic.indicator_code = 'rsi_14' THEN iv.value_numeric END) AS rsi_14,
  MAX(CASE WHEN ic.indicator_code = 'macd' THEN iv.value_numeric END) AS macd,
  MAX(CASE WHEN ic.indicator_code = 'macd_signal' THEN iv.value_numeric END) AS macd_signal,
  MAX(CASE WHEN ic.indicator_code = 'macd_histogram' THEN iv.value_numeric END) AS macd_histogram,
  MAX(CASE WHEN ic.indicator_code = 'stoch_k' THEN iv.value_numeric END) AS stoch_k,
  MAX(CASE WHEN ic.indicator_code = 'stoch_d' THEN iv.value_numeric END) AS stoch_d,
  
  -- Volatility Indicators
  MAX(CASE WHEN ic.indicator_code = 'atr_14' THEN iv.value_numeric END) AS atr_14,
  MAX(CASE WHEN ic.indicator_code = 'bb_upper' THEN iv.value_numeric END) AS bb_upper,
  MAX(CASE WHEN ic.indicator_code = 'bb_middle' THEN iv.value_numeric END) AS bb_middle,
  MAX(CASE WHEN ic.indicator_code = 'bb_lower' THEN iv.value_numeric END) AS bb_lower,
  
  -- Volume Indicators
  MAX(CASE WHEN ic.indicator_code = 'obv' THEN iv.value_numeric END) AS obv,
  MAX(CASE WHEN ic.indicator_code = 'mfi_14' THEN iv.value_numeric END) AS mfi_14,
  MAX(CASE WHEN ic.indicator_code = 'volume_sma_20' THEN iv.value_numeric END) AS volume_sma_20,
  
  -- ADX System
  MAX(CASE WHEN ic.indicator_code = 'adx_14' THEN iv.value_numeric END) AS adx_14,
  MAX(CASE WHEN ic.indicator_code = 'di_plus' THEN iv.value_numeric END) AS di_plus,
  MAX(CASE WHEN ic.indicator_code = 'di_minus' THEN iv.value_numeric END) AS di_minus,
  
  -- SuperTrend
  MAX(CASE WHEN ic.indicator_code = 'supertrend' THEN iv.value_numeric END) AS supertrend,
  MAX(CASE WHEN ic.indicator_code = 'supertrend_direction' THEN iv.value_numeric END) AS supertrend_direction,
  
  -- Composite Signals
  MAX(CASE WHEN ic.indicator_code = 'trend_strength' THEN iv.value_numeric END) AS trend_strength,
  MAX(CASE WHEN ic.indicator_code = 'signal_confidence' THEN iv.value_numeric END) AS signal_confidence,
  MAX(CASE WHEN ic.indicator_code = 'risk_level' THEN iv.value_numeric END) AS risk_level,
  
  -- Metadata
  MAX(iv.calculated_at) AS last_calculated
FROM vni.indicator_values_v2 iv
INNER JOIN vni.dim_symbols ds ON iv.symbol_id = ds.symbol_id
INNER JOIN vni.indicator_config_v2 ic ON iv.indicator_id = ic.indicator_id
WHERE iv.date >= CURRENT_DATE - INTERVAL '90 days'
  AND ds.is_active = TRUE
GROUP BY ds.symbol_code, iv.date;

-- Indexes for materialized view
CREATE INDEX idx_mv_dashboard_symbol_date 
  ON vni.mv_indicator_dashboard(symbol, date DESC);

CREATE INDEX idx_mv_dashboard_date 
  ON vni.mv_indicator_dashboard(date DESC);

-- Log
DO $$ 
BEGIN
  RAISE NOTICE 'Materialized view created: % rows', 
    (SELECT COUNT(*) FROM vni.mv_indicator_dashboard);
END $$;

-- ---------------------------------------------------------------------------
-- 4.3: Refresh Function for Materialized View
-- ---------------------------------------------------------------------------

CREATE OR REPLACE FUNCTION vni.refresh_indicator_dashboard()
RETURNS void AS $$
BEGIN
  REFRESH MATERIALIZED VIEW CONCURRENTLY vni.mv_indicator_dashboard;
  RAISE NOTICE 'Indicator dashboard refreshed at %', NOW();
END;
$$ LANGUAGE plpgsql;

-- ============================================================================
-- PHASE 5: PERFORMANCE ANALYSIS
-- ============================================================================

-- Run ANALYZE to update statistics
ANALYZE vni.dim_symbols;
ANALYZE vni.indicator_config_v2;
ANALYZE vni.indicator_values_v2;

-- Log final statistics
DO $$
DECLARE
  old_size TEXT;
  new_size TEXT;
  backup_size TEXT;
  total_reduction TEXT;
BEGIN
  -- Get table sizes
  SELECT pg_size_pretty(pg_total_relation_size('vni.indicator_values')) INTO old_size;
  SELECT pg_size_pretty(pg_total_relation_size('vni.indicator_values_v2')) INTO new_size;
  SELECT pg_size_pretty(pg_total_relation_size('vni.indicator_values_backup_20251105')) INTO backup_size;
  
  RAISE NOTICE '=================================================';
  RAISE NOTICE 'Storage Optimization Results';
  RAISE NOTICE '=================================================';
  RAISE NOTICE 'Old table size: %', old_size;
  RAISE NOTICE 'New table size: %', new_size;
  RAISE NOTICE 'Backup table size: %', backup_size;
  RAISE NOTICE '=================================================';
END $$;

-- Display query performance comparison
EXPLAIN ANALYZE
SELECT 
  ds.symbol_code,
  iv.date,
  ic.indicator_code,
  iv.value_numeric
FROM vni.indicator_values_v2 iv
INNER JOIN vni.dim_symbols ds ON iv.symbol_id = ds.symbol_id
INNER JOIN vni.indicator_config_v2 ic ON iv.indicator_id = ic.indicator_id
WHERE ds.symbol_code = 'VCB'
  AND iv.date >= CURRENT_DATE - INTERVAL '30 days'
  AND ic.category = 'momentum'
ORDER BY iv.date DESC
LIMIT 100;

-- ============================================================================
-- PHASE 6: CLEANUP INSTRUCTIONS (DO NOT RUN YET)
-- ============================================================================

-- After testing for 7-30 days, if everything works:
-- 
-- 1. Rename old table:
--    ALTER TABLE vni.indicator_values RENAME TO indicator_values_deprecated;
--
-- 2. Rename new table:
--    ALTER TABLE vni.indicator_values_v2 RENAME TO indicator_values;
--
-- 3. Update view to use new table name (or drop view if not needed)
--
-- 4. Drop backup after 30 days:
--    DROP TABLE vni.indicator_values_backup_20251105;
--
-- 5. Drop deprecated table after confirming all queries work:
--    DROP TABLE vni.indicator_values_deprecated;

RAISE NOTICE '=================================================';
RAISE NOTICE 'Migration 005 Completed Successfully!';
RAISE NOTICE '=================================================';
RAISE NOTICE 'Next Steps:';
RAISE NOTICE '1. Test queries using vni.v_indicator_values view';
RAISE NOTICE '2. Update application code to use indicator_values_v2 or view';
RAISE NOTICE '3. Monitor performance for 7-30 days';
RAISE NOTICE '4. Run cleanup phase after validation';
RAISE NOTICE '=================================================';
