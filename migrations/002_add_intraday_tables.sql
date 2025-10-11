-- Migration: Add intraday data tables for Vietnam stock market
-- Date: 2025-10-11
-- Purpose: Store tick-by-tick trading data and realtime price updates

-- Table 1: stock_data_detail - Lưu dữ liệu chi tiết theo từng lệnh (tick data)
CREATE TABLE IF NOT EXISTS vni.stock_data_detail (
    id BIGSERIAL PRIMARY KEY,
    symbol VARCHAR(20) NOT NULL,
    trade_time TIMESTAMP NOT NULL,                    -- Thời gian giao dịch chính xác
    price DECIMAL(18, 2) NOT NULL,                   -- Giá khớp lệnh
    volume BIGINT NOT NULL,                           -- Khối lượng
    change_percent DECIMAL(10, 2),                   -- % thay đổi so với giá tham chiếu
    side VARCHAR(10),                                 -- 'BUY' hoặc 'SELL' (nếu có)
    match_type VARCHAR(20),                          -- Loại khớp lệnh (ATO, ATC, MP, ...)
    accumulated_volume BIGINT,                       -- Tổng KL giao dịch trong ngày tính đến thời điểm
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    CONSTRAINT stock_data_detail_unique UNIQUE (symbol, trade_time)
);

-- Index cho query nhanh
CREATE INDEX idx_stock_data_detail_symbol ON vni.stock_data_detail(symbol);
CREATE INDEX idx_stock_data_detail_time ON vni.stock_data_detail(trade_time);
CREATE INDEX idx_stock_data_detail_symbol_time ON vni.stock_data_detail(symbol, trade_time DESC);

-- Table 2: stock_data_detail_config - Cấu hình mã nào được lấy dữ liệu chi tiết
CREATE TABLE IF NOT EXISTS vni.stock_data_detail_config (
    symbol VARCHAR(20) PRIMARY KEY,
    is_active BOOLEAN DEFAULT true NOT NULL,
    enable_intraday BOOLEAN DEFAULT true,            -- Lấy dữ liệu intraday hay không
    enable_realtime BOOLEAN DEFAULT false,           -- Lấy dữ liệu realtime hay không
    update_interval_seconds INT DEFAULT 60,          -- Tần suất update (giây)
    priority INT DEFAULT 0,                          -- Độ ưu tiên (cao hơn = quan trọng hơn)
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Table 3: stock_realtime_price - Giá realtime hiện tại
CREATE TABLE IF NOT EXISTS vni.stock_realtime_price (
    symbol VARCHAR(20) PRIMARY KEY,
    last_price DECIMAL(18, 2),
    last_volume BIGINT,
    last_time TIMESTAMP,
    
    -- Giá tham chiếu và biên độ
    reference_price DECIMAL(18, 2),
    ceiling_price DECIMAL(18, 2),
    floor_price DECIMAL(18, 2),
    
    -- Giá khớp trong ngày
    open_price DECIMAL(18, 2),
    high_price DECIMAL(18, 2),
    low_price DECIMAL(18, 2),
    
    -- Khối lượng
    total_volume BIGINT,
    total_value DECIMAL(20, 2),
    
    -- Giá mua/bán tốt nhất (best bid/ask)
    bid_price_1 DECIMAL(18, 2),
    bid_volume_1 BIGINT,
    ask_price_1 DECIMAL(18, 2),
    ask_volume_1 BIGINT,
    
    -- Thay đổi
    change_value DECIMAL(18, 2),
    change_percent DECIMAL(10, 2),
    
    -- Metadata
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    CONSTRAINT fk_realtime_config FOREIGN KEY (symbol) 
        REFERENCES vni.stock_data_detail_config(symbol)
);

-- Index
CREATE INDEX idx_realtime_updated ON vni.stock_realtime_price(updated_at DESC);

-- Table 4: sync_log - Log lịch sử sync để tránh duplicate
CREATE TABLE IF NOT EXISTS vni.sync_log (
    id BIGSERIAL PRIMARY KEY,
    sync_type VARCHAR(50) NOT NULL,                  -- 'daily', 'intraday', 'realtime'
    symbol VARCHAR(20),
    sync_date DATE NOT NULL,
    start_time TIMESTAMP,
    end_time TIMESTAMP,
    status VARCHAR(20),                               -- 'success', 'error', 'partial'
    records_count INT DEFAULT 0,
    error_message TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_sync_log_type_date ON vni.sync_log(sync_type, sync_date DESC);
CREATE INDEX idx_sync_log_symbol_date ON vni.sync_log(symbol, sync_date DESC);

-- Comments
COMMENT ON TABLE vni.stock_data_detail IS 'Lưu dữ liệu tick-by-tick (chi tiết từng lệnh khớp)';
COMMENT ON TABLE vni.stock_data_detail_config IS 'Cấu hình mã nào được lấy dữ liệu chi tiết';
COMMENT ON TABLE vni.stock_realtime_price IS 'Giá realtime hiện tại của mã cổ phiếu';
COMMENT ON TABLE vni.sync_log IS 'Log lịch sử đồng bộ dữ liệu';

-- Sample data cho testing
INSERT INTO vni.stock_data_detail_config (symbol, is_active, enable_intraday, enable_realtime, priority, notes)
VALUES 
    ('VCB', true, true, true, 100, 'Vietcombank - Blue chip'),
    ('VNM', true, true, true, 100, 'Vinamilk - Blue chip'),
    ('FPT', true, true, true, 95, 'FPT - Tech leader'),
    ('HPG', true, true, false, 90, 'Hoa Phat - Steel'),
    ('VHM', true, true, false, 85, 'Vinhomes - Real estate')
ON CONFLICT (symbol) DO NOTHING;
