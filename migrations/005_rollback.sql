-- ============================================================================
-- Migration 005 Rollback Script
-- Date: 2025-11-05
-- Purpose: Rollback optimization if issues are found
-- ============================================================================

-- IMPORTANT: Only run this if migration fails or data issues are found
-- This will restore the original schema from backup

BEGIN;

-- Step 1: Verify backup exists
DO $$
DECLARE
  backup_count BIGINT;
BEGIN
  SELECT COUNT(*) INTO backup_count FROM vni.indicator_values_backup_20251105;
  
  IF backup_count = 0 THEN
    RAISE EXCEPTION 'Backup table is empty! Cannot rollback safely.';
  END IF;
  
  RAISE NOTICE 'Backup verified: % rows', backup_count;
END $$;

-- Step 2: Drop new objects
DROP MATERIALIZED VIEW IF EXISTS vni.mv_indicator_dashboard CASCADE;
DROP VIEW IF EXISTS vni.v_indicator_values CASCADE;
DROP FUNCTION IF EXISTS vni.refresh_indicator_dashboard() CASCADE;

DROP TABLE IF EXISTS vni.indicator_values_v2 CASCADE;
DROP TABLE IF EXISTS vni.indicator_config_v2 CASCADE;
DROP TABLE IF EXISTS vni.dim_symbols CASCADE;

RAISE NOTICE 'New schema objects dropped';

-- Step 3: Restore from backup (if original table was modified)
-- Only uncomment if you renamed/dropped the original table

-- TRUNCATE vni.indicator_values;
-- INSERT INTO vni.indicator_values SELECT * FROM vni.indicator_values_backup_20251105;

RAISE NOTICE 'Rollback complete. Original schema restored.';

COMMIT;

-- Optional: Drop backup after confirming rollback success
-- DROP TABLE vni.indicator_values_backup_20251105;
