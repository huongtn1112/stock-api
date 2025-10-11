-- Migration: Add missing_day table for configurable special closure dates
-- Date: 2025-10-12

-- Create missing_day table in vni schema
CREATE TABLE IF NOT EXISTS vni.missing_day (
    id SERIAL PRIMARY KEY,
    date DATE NOT NULL UNIQUE,
    reason TEXT NOT NULL,
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Add index for performance
CREATE INDEX IF NOT EXISTS idx_missing_day_date ON vni.missing_day(date);
CREATE INDEX IF NOT EXISTS idx_missing_day_active ON vni.missing_day(is_active);

-- Add some initial data (examples)
INSERT INTO vni.missing_day (date, reason, is_active) VALUES
    ('2025-10-13', 'KRX system upgrade', true),
    ('2025-12-24', 'Christmas Eve closure', true),
    ('2025-12-25', 'Christmas Day', true),
    ('2025-12-31', 'New Year Eve closure', true)
ON CONFLICT (date) DO NOTHING;

-- Add comment
COMMENT ON TABLE vni.missing_day IS 'Configurable special closure dates that should be treated as non-trading days';
COMMENT ON COLUMN vni.missing_day.date IS 'The date that should be treated as a non-trading day';
COMMENT ON COLUMN vni.missing_day.reason IS 'Reason for the closure (e.g., KRX upgrade, holiday, etc.)';
COMMENT ON COLUMN vni.missing_day.is_active IS 'Whether this closure is currently active';