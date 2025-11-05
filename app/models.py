"""SQLAlchemy ORM models."""
from datetime import date as date_type, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    Date,
    DateTime,
    String,
    Boolean,
    BigInteger,
    Integer,
    DECIMAL,
    Text,
    Float,
    PrimaryKeyConstraint,
    ForeignKey,
    Index,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class StockConfig(Base):
    """Stock configuration table model."""
    
    __tablename__ = "stock_config"
    __table_args__ = {"schema": "vni"}
    
    symbol: Mapped[str] = mapped_column(String(10), primary_key=True)
    industry: Mapped[str] = mapped_column(String(100), nullable=False)
    exchange: Mapped[Optional[str]] = mapped_column(String(10), nullable=True, default="HOSE")
    is_active: Mapped[Optional[bool]] = mapped_column(Boolean, default=True, nullable=True)
    created_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    def __repr__(self) -> str:
        return f"<StockConfig(symbol={self.symbol}, is_active={self.is_active})>"


class StockData(Base):
    """Stock data table model - matches existing schema.
    
    Note: Using extend_existing=True to reflect existing table structure.
    The table has a UNIQUE constraint on (symbol, date) which we use as primary key.
    """
    
    __tablename__ = "stock_data"
    __table_args__ = (
        PrimaryKeyConstraint("symbol", "date"),
        {"schema": "vni", "extend_existing": True}
    )
    
    symbol: Mapped[str] = mapped_column(Text, nullable=False, primary_key=True)
    date: Mapped[datetime] = mapped_column(DateTime, nullable=False, primary_key=True)
    open: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    high: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    low: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    close: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    volume: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    
    def __repr__(self) -> str:
        return f"<StockData(symbol={self.symbol}, date={self.date})>"


class StockDataDetailConfig(Base):
    """Configuration for which symbols to fetch intraday data."""
    
    __tablename__ = "stock_data_detail_config"
    __table_args__ = {"schema": "vni"}
    
    symbol: Mapped[str] = mapped_column(String(20), primary_key=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    enable_intraday: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    enable_realtime: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    update_interval_seconds: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    priority: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    def __repr__(self) -> str:
        return f"<StockDataDetailConfig(symbol={self.symbol}, intraday={self.enable_intraday}, realtime={self.enable_realtime})>"


class StockDataDetail(Base):
    """Intraday tick-by-tick data table."""
    
    __tablename__ = "stock_data_detail"
    __table_args__ = (
        PrimaryKeyConstraint("id"),
        Index("idx_stock_data_detail_symbol", "symbol"),
        Index("idx_stock_data_detail_time", "trade_time"),
        Index("idx_stock_data_detail_symbol_time", "symbol", "trade_time"),
        {"schema": "vni"}
    )
    
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(20), nullable=False)
    trade_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    price: Mapped[Decimal] = mapped_column(DECIMAL(18, 2), nullable=False)
    volume: Mapped[int] = mapped_column(BigInteger, nullable=False)
    change_percent: Mapped[Optional[Decimal]] = mapped_column(DECIMAL(10, 2), nullable=True)
    side: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    match_type: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    accumulated_volume: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    
    def __repr__(self) -> str:
        return f"<StockDataDetail(symbol={self.symbol}, time={self.trade_time}, price={self.price})>"


class StockRealtimePrice(Base):
    """Realtime price data table."""
    
    __tablename__ = "stock_realtime_price"
    __table_args__ = (
        Index("idx_realtime_updated", "updated_at"),
        {"schema": "vni"}
    )
    
    symbol: Mapped[str] = mapped_column(String(20), ForeignKey('vni.stock_data_detail_config.symbol'), primary_key=True)
    
    last_price: Mapped[Optional[Decimal]] = mapped_column(DECIMAL(18, 2), nullable=True)
    last_volume: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    last_time: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    reference_price: Mapped[Optional[Decimal]] = mapped_column(DECIMAL(18, 2), nullable=True)
    ceiling_price: Mapped[Optional[Decimal]] = mapped_column(DECIMAL(18, 2), nullable=True)
    floor_price: Mapped[Optional[Decimal]] = mapped_column(DECIMAL(18, 2), nullable=True)
    
    open_price: Mapped[Optional[Decimal]] = mapped_column(DECIMAL(18, 2), nullable=True)
    high_price: Mapped[Optional[Decimal]] = mapped_column(DECIMAL(18, 2), nullable=True)
    low_price: Mapped[Optional[Decimal]] = mapped_column(DECIMAL(18, 2), nullable=True)
    
    total_volume: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    total_value: Mapped[Optional[Decimal]] = mapped_column(DECIMAL(20, 2), nullable=True)
    
    bid_price_1: Mapped[Optional[Decimal]] = mapped_column(DECIMAL(18, 2), nullable=True)
    bid_volume_1: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    ask_price_1: Mapped[Optional[Decimal]] = mapped_column(DECIMAL(18, 2), nullable=True)
    ask_volume_1: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    
    change_value: Mapped[Optional[Decimal]] = mapped_column(DECIMAL(18, 2), nullable=True)
    change_percent: Mapped[Optional[Decimal]] = mapped_column(DECIMAL(10, 2), nullable=True)
    
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    def __repr__(self) -> str:
        return f"<StockRealtimePrice(symbol={self.symbol}, price={self.last_price})>"


class SyncLog(Base):
    """Sync history log table."""
    
    __tablename__ = "sync_log"
    __table_args__ = (
        Index("idx_sync_log_type_date", "sync_type", "sync_date"),
        Index("idx_sync_log_symbol_date", "symbol", "sync_date"),
        {"schema": "vni"}
    )
    
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    sync_type: Mapped[str] = mapped_column(String(50), nullable=False)
    symbol: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    sync_date: Mapped[date_type] = mapped_column(Date, nullable=False)
    start_time: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    end_time: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    status: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    records_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    
    def __repr__(self) -> str:
        return f"<SyncLog(type={self.sync_type}, symbol={self.symbol}, date={self.sync_date}, status={self.status})>"


class MissingDay(Base):
    """Missing days table for special closure dates."""
    
    __tablename__ = "missing_day"
    __table_args__ = (
        Index("idx_missing_day_date", "date"),
        {"schema": "vni"}
    )
    
    date: Mapped[date_type] = mapped_column(Date, primary_key=True)
    reason: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    
    def __repr__(self) -> str:
        return f"<MissingDay(date={self.date}, reason={self.reason})>"


class IndicatorValue(Base):
    """
    Vertical format indicator storage - one row per indicator value.
    
    **UPDATED (2025-11-05):** Now points to optimized view for better performance.
    - Uses v_indicator_values view (backed by indicator_values_v2)
    - 47% storage reduction
    - 10x faster queries with integer joins
    - Backward compatible (same columns as old table)
    
    Original Design:
    - Flexible schema - add new indicators without ALTER TABLE
    - Efficient for sparse data
    - Easy to extend
    """
    
    __tablename__ = "v_indicator_values"  # ← Changed from indicator_values to view
    __table_args__ = (
        # Note: Indexes are on underlying tables, view doesn't have indexes
        # But queries benefit from indexes on indicator_values_v2
        {"schema": "vni", "extend_existing": True}
    )
    
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(10), nullable=False)
    date: Mapped[date_type] = mapped_column(Date, nullable=False)
    indicator_name: Mapped[str] = mapped_column(String(50), nullable=False)
    value_numeric: Mapped[Optional[Decimal]] = mapped_column(DECIMAL(18, 6), nullable=True)
    value_text: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    calculated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    
    def __repr__(self) -> str:
        return f"<IndicatorValue(symbol={self.symbol}, date={self.date}, indicator={self.indicator_name})>"


class IndicatorCalculationLog(Base):
    """Audit log for indicator calculations per symbol."""
    
    __tablename__ = "indicator_calculation_log"
    __table_args__ = (
        Index("idx_calc_log_symbol", "symbol"),
        Index("idx_calc_log_type", "calculation_type"),
        Index("idx_calc_log_date", "calculated_at"),
        {"schema": "vni", "extend_existing": True}
    )
    
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(10), nullable=False)
    calculation_type: Mapped[str] = mapped_column(String(20), nullable=False)
    from_date: Mapped[date_type] = mapped_column(Date, nullable=False)
    to_date: Mapped[date_type] = mapped_column(Date, nullable=False)
    records_calculated: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duration_seconds: Mapped[Decimal] = mapped_column(DECIMAL(10, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    calculated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    
    def __repr__(self) -> str:
        return f"<IndicatorCalculationLog(symbol={self.symbol}, type={self.calculation_type}, status={self.status})>"

    
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(20), nullable=False)
    calculation_type: Mapped[str] = mapped_column(String(50), nullable=False)
    from_date: Mapped[date_type] = mapped_column(Date, nullable=False)
    to_date: Mapped[date_type] = mapped_column(Date, nullable=False)
    records_calculated: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duration_seconds: Mapped[Decimal] = mapped_column(DECIMAL(10, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    calculated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    
    def __repr__(self) -> str:
        return f"<IndicatorCalculationLog(symbol={self.symbol}, type={self.calculation_type}, status={self.status})>"

