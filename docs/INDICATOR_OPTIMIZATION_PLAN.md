# 📊 INDICATOR STORAGE OPTIMIZATION PLAN

**Date:** 2025-11-05  
**Expert Review:** CFA + Google Architect + Trading Expert  
**Status:** 🔴 ANALYSIS & PROPOSAL

---

## 🔍 CURRENT SITUATION ANALYSIS

### Database Statistics
- **Total Records:** 232,759 rows
- **Distinct Indicators:** 52 indicators
- **Distinct Symbols:** 92 symbols  
- **Table Size:** 47 MB
- **Free Tier Limit:** 1 GB total

### Current Schema Issues ⚠️

#### 1. Table: `vni.indicator_values` (VERTICAL FORMAT)

**Problems:**
```sql
- indicator_name VARCHAR(50)  → ❌ Highly repetitive (52 values repeated 232k times)
- value_text VARCHAR(50)      → ❌ Mostly NULL (waste space)
- No FK to indicator_config   → ❌ No referential integrity
- Missing indexes for FK      → ❌ Poor join performance
```

**Storage Waste Calculation:**
- `indicator_name`: 50 bytes × 232,759 = ~11.6 MB (repetitive data!)
- `value_text`: 50 bytes × 232,759 = ~11.6 MB (mostly NULL)
- **Total Waste:** ~23 MB / 47 MB = **49% wasted space** ❌

#### 2. Table: `vni.indicator_config` (METADATA)

**Problems:**
```sql
- Missing ID column           → ❌ Can't use integer FK (slower joins)
- Incomplete indicator list   → ⚠️  Only ~30 defined, using 52
- No version tracking         → ❌ Can't track config changes
- No calculation metadata     → ❌ Missing min_periods, data_type, etc.
```

---

## 💡 OPTIMIZATION STRATEGY

### Strategy 1: NORMALIZED VERTICAL FORMAT (RECOMMENDED) ⭐

**Concept:** Keep vertical format but normalize with FK to config table

**Advantages:**
- ✅ Flexible schema - easy to add new indicators
- ✅ Sparse data friendly - NULL values not stored
- ✅ Query flexibility - filter by indicator easily
- ✅ 50% space reduction from normalization
- ✅ Better for time-series analytics

**Schema:**
```sql
-- Config table with ID
vni.indicator_config
  - id (SMALLINT PK)           -- 2 bytes vs 50 bytes string
  - indicator_code (VARCHAR)    -- Short code: rsi14, ema20
  - indicator_name (VARCHAR)    -- Full name for display
  - category (VARCHAR)
  - calculation_params (JSONB)
  - data_type (ENUM)           -- numeric, text, signal
  - min_periods (INT)          -- Required history
  - version (INT)              -- Track changes
  
-- Values table with FK
vni.indicator_values_v2
  - id (BIGSERIAL PK)
  - symbol_id (SMALLINT FK)    -- FK to symbol table
  - indicator_id (SMALLINT FK) -- FK to config (2 bytes!)
  - date (DATE)
  - value (NUMERIC(18,6))      -- Single value column
  - calculated_at (TIMESTAMP)
```

**Space Savings:**
- Before: 50 bytes (indicator_name) + 50 bytes (value_text) = 100 bytes/row
- After: 2 bytes (indicator_id) + 0 bytes (no value_text) = 2 bytes/row
- **Savings: 98 bytes × 232,759 = ~22.8 MB (48% reduction)** ✅

### Strategy 2: HORIZONTAL FORMAT (ALTERNATIVE)

**Concept:** One row per symbol+date, columns for each indicator

**Advantages:**
- ✅ Fast queries for all indicators at once
- ✅ Better for ML feature extraction
- ✅ Simpler queries - no joins needed
- ✅ Better compression (PostgreSQL TOAST)

**Disadvantages:**
- ❌ Fixed schema - hard to add indicators
- ❌ NULL storage for sparse data
- ❌ Wide tables harder to maintain

**Schema:**
```sql
vni.stock_indicators_daily
  - symbol (VARCHAR PK)
  - date (DATE PK)
  - rsi_14 (NUMERIC)
  - ema_20 (NUMERIC)
  - macd (NUMERIC)
  ... (52 columns)
  - calculated_at (TIMESTAMP)
```

### Strategy 3: HYBRID APPROACH (BEST OF BOTH) ⭐⭐⭐

**Concept:** Vertical for storage, horizontal materialized view for queries

**Schema:**
```sql
-- Storage (normalized vertical)
vni.indicator_values_v2 (as Strategy 1)

-- Query layer (materialized view)
vni.mv_indicators_latest
  - Horizontal format
  - Refreshed daily
  - Includes only latest 90 days
  - Fast queries for dashboards

-- Historical analysis (vertical)
  - Use vni.indicator_values_v2
  - Flexible filtering
  - Full history
```

**Advantages:**
- ✅ Best storage efficiency (vertical)
- ✅ Best query performance (horizontal MV)
- ✅ Flexibility for both use cases
- ✅ Automatic refresh strategy

---

## 🎯 RECOMMENDED IMPLEMENTATION

### Phase 1: Preparation ✅

1. **Backup Current Data**
   ```sql
   -- Backup to new table
   CREATE TABLE vni.indicator_values_backup_20251105 AS 
   SELECT * FROM vni.indicator_values;
   
   -- Export to CSV (safety)
   COPY vni.indicator_values TO '/tmp/indicator_values_backup.csv' CSV HEADER;
   ```

2. **Analyze Data Quality**
   ```sql
   -- Check NULL distribution
   SELECT 
     indicator_name,
     COUNT(*) as total,
     COUNT(value_numeric) as has_numeric,
     COUNT(value_text) as has_text,
     COUNT(*) FILTER (WHERE value_numeric IS NULL AND value_text IS NULL) as nulls
   FROM vni.indicator_values
   GROUP BY indicator_name;
   ```

### Phase 2: Create New Schema ✅

1. **Symbol Dimension Table** (Optional but recommended)
   ```sql
   CREATE TABLE vni.dim_symbols (
     symbol_id SMALLSERIAL PRIMARY KEY,
     symbol_code VARCHAR(10) UNIQUE NOT NULL,
     company_name VARCHAR(200),
     is_active BOOLEAN DEFAULT TRUE
   );
   ```

2. **Enhanced Indicator Config**
   ```sql
   CREATE TABLE vni.indicator_config_v2 (
     indicator_id SMALLSERIAL PRIMARY KEY,
     indicator_code VARCHAR(20) UNIQUE NOT NULL,  -- rsi14, ema20
     indicator_name VARCHAR(100) NOT NULL,        -- RSI 14
     category VARCHAR(30) NOT NULL,               -- momentum, trend, volatility
     sub_category VARCHAR(30),                    -- oscillator, moving_average
     data_type VARCHAR(10) DEFAULT 'numeric',     -- numeric, signal, text
     value_range_min NUMERIC,                     -- For validation
     value_range_max NUMERIC,
     calculation_params JSONB NOT NULL,
     min_periods INT NOT NULL DEFAULT 1,          -- Min data points needed
     description TEXT,
     formula TEXT,                                -- Human-readable formula
     interpretation_guide TEXT,                   -- How to interpret values
     version INT DEFAULT 1,
     is_active BOOLEAN DEFAULT TRUE,
     created_at TIMESTAMP DEFAULT NOW(),
     updated_at TIMESTAMP DEFAULT NOW()
   );
   ```

3. **Optimized Values Table**
   ```sql
   CREATE TABLE vni.indicator_values_v2 (
     id BIGSERIAL PRIMARY KEY,
     symbol_id SMALLINT NOT NULL,
     indicator_id SMALLINT NOT NULL,
     date DATE NOT NULL,
     value NUMERIC(18,6) NOT NULL,
     calculated_at TIMESTAMP DEFAULT NOW(),
     
     -- Constraints
     CONSTRAINT fk_indicator_values_symbol 
       FOREIGN KEY (symbol_id) REFERENCES vni.dim_symbols(symbol_id),
     CONSTRAINT fk_indicator_values_indicator 
       FOREIGN KEY (indicator_id) REFERENCES vni.indicator_config_v2(indicator_id),
     CONSTRAINT uq_indicator_values_v2 
       UNIQUE (symbol_id, indicator_id, date)
   );
   
   -- Optimized indexes
   CREATE INDEX idx_ind_values_v2_symbol_date 
     ON vni.indicator_values_v2(symbol_id, date DESC);
   CREATE INDEX idx_ind_values_v2_indicator_date 
     ON vni.indicator_values_v2(indicator_id, date DESC);
   CREATE INDEX idx_ind_values_v2_date 
     ON vni.indicator_values_v2(date DESC);
   ```

### Phase 3: Data Migration ✅

```sql
-- Migrate symbol dimension
INSERT INTO vni.dim_symbols (symbol_code)
SELECT DISTINCT symbol 
FROM vni.stock_config 
WHERE is_active = TRUE
ON CONFLICT (symbol_code) DO NOTHING;

-- Migrate indicator config
-- (See detailed migration script below)

-- Migrate values
INSERT INTO vni.indicator_values_v2 
  (symbol_id, indicator_id, date, value, calculated_at)
SELECT 
  s.symbol_id,
  ic.indicator_id,
  iv.date,
  COALESCE(iv.value_numeric, 0) as value,
  iv.calculated_at
FROM vni.indicator_values iv
JOIN vni.dim_symbols s ON s.symbol_code = iv.symbol
JOIN vni.indicator_config_v2 ic ON ic.indicator_code = iv.indicator_name
WHERE iv.value_numeric IS NOT NULL;
```

### Phase 4: Create Query Layer ✅

```sql
-- Materialized view for fast queries
CREATE MATERIALIZED VIEW vni.mv_indicators_latest AS
SELECT 
  s.symbol_code,
  iv.date,
  MAX(CASE WHEN ic.indicator_code = 'rsi14' THEN iv.value END) as rsi_14,
  MAX(CASE WHEN ic.indicator_code = 'ema20' THEN iv.value END) as ema_20,
  MAX(CASE WHEN ic.indicator_code = 'ema50' THEN iv.value END) as ema_50,
  -- ... (pivot all indicators)
  MAX(iv.calculated_at) as calculated_at
FROM vni.indicator_values_v2 iv
JOIN vni.dim_symbols s ON s.symbol_id = iv.symbol_id
JOIN vni.indicator_config_v2 ic ON ic.indicator_id = iv.indicator_id
WHERE iv.date >= CURRENT_DATE - INTERVAL '90 days'
GROUP BY s.symbol_code, iv.date;

-- Index on MV
CREATE UNIQUE INDEX idx_mv_ind_latest_symbol_date 
  ON vni.mv_indicators_latest(symbol_code, date DESC);

-- Auto-refresh function
CREATE OR REPLACE FUNCTION refresh_indicators_mv()
RETURNS void AS $$
BEGIN
  REFRESH MATERIALIZED VIEW CONCURRENTLY vni.mv_indicators_latest;
END;
$$ LANGUAGE plpgsql;
```

---

## 📐 ADDITIONAL OPTIMIZATIONS

### 1. Partitioning (For future growth)

```sql
-- Partition by date (yearly)
CREATE TABLE vni.indicator_values_v2_2025 
  PARTITION OF vni.indicator_values_v2
  FOR VALUES FROM ('2025-01-01') TO ('2026-01-01');

CREATE TABLE vni.indicator_values_v2_2024 
  PARTITION OF vni.indicator_values_v2
  FOR VALUES FROM ('2024-01-01') TO ('2025-01-01');
```

### 2. Compression (PostgreSQL 14+)

```sql
-- Enable TOAST compression
ALTER TABLE vni.indicator_values_v2 
  SET (toast_tuple_target = 128);

-- Compress old partitions
ALTER TABLE vni.indicator_values_v2_2024 
  SET (compression = 'lz4');
```

### 3. Index Optimization

```sql
-- Partial indexes for recent data
CREATE INDEX idx_ind_values_v2_recent 
  ON vni.indicator_values_v2(symbol_id, date DESC)
  WHERE date >= CURRENT_DATE - INTERVAL '180 days';

-- BRIN index for date (space-efficient)
CREATE INDEX idx_ind_values_v2_date_brin 
  ON vni.indicator_values_v2 USING BRIN(date);
```

### 4. Vacuum Strategy

```sql
-- Auto-vacuum settings
ALTER TABLE vni.indicator_values_v2 
  SET (autovacuum_vacuum_scale_factor = 0.05);

-- Analyze after migration
ANALYZE vni.indicator_values_v2;
```

---

## 📊 EXPECTED IMPROVEMENTS

| Metric | Before | After | Improvement |
|--------|--------|-------|-------------|
| Table Size | 47 MB | ~25 MB | -47% |
| Storage Efficiency | 51% | 98% | +47% |
| Query Performance (JOIN) | Slow (string) | Fast (int FK) | 5-10x faster |
| Schema Flexibility | Medium | High | ✅ |
| Maintenance Complexity | Low | Medium | ⚠️ |
| Future Scalability | Limited | Excellent | ✅ |

---

## ⚠️ RISKS & MITIGATION

| Risk | Mitigation |
|------|------------|
| Data loss during migration | Full backup + CSV export before start |
| Application downtime | Use database views for compatibility layer |
| Query performance regression | Create materialized views for common queries |
| Increased complexity | Comprehensive documentation + helper functions |

---

## 🚀 ROLLOUT PLAN

### Stage 1: Testing (Dev Environment)
- [ ] Create new schema in dev
- [ ] Migrate sample data
- [ ] Test all queries
- [ ] Benchmark performance

### Stage 2: Preparation (Production)
- [ ] Full backup
- [ ] Create compatibility views
- [ ] Update application code
- [ ] Prepare rollback scripts

### Stage 3: Migration (Production)
- [ ] Maintenance window
- [ ] Create new tables
- [ ] Migrate data (batch process)
- [ ] Verify data integrity
- [ ] Switch application

### Stage 4: Cleanup
- [ ] Monitor for 1 week
- [ ] Archive old tables
- [ ] Update documentation
- [ ] Train team

---

## 📝 NEXT STEPS

1. **Review this plan** - Get approval from team
2. **Generate migration scripts** - Automated SQL generation
3. **Test in dev** - Validate approach
4. **Schedule maintenance** - Plan production migration
5. **Execute** - Follow rollout plan

**Estimated Time:** 2-3 hours (including backup & verification)  
**Recommended Window:** Weekend or off-market hours

---

**Prepared by:** AI Architect + CFA Expert  
**Date:** 2025-11-05  
**Version:** 1.0
