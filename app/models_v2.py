"""
Optimized database models for indicator storage V2.

New normalized schema with:
- dim_symbols: Symbol dimension table
- indicator_config_v2: Indicator metadata
- indicator_values_v2: Optimized vertical storage with integer FKs
"""

from datetime import datetime, date as date_type
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    BigInteger, SmallInteger, Integer, String, Date, DateTime, 
    DECIMAL, Boolean, Text, Index, ForeignKey, JSON
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class DimSymbol(Base):
    """Symbol dimension table - normalized symbol storage."""
    
    __tablename__ = "dim_symbols"
    __table_args__ = {"schema": "vni"}
    
    symbol_id: Mapped[int] = mapped_column(SmallInteger, primary_key=True, autoincrement=True)
    symbol_code: Mapped[str] = mapped_column(String(10), unique=True, nullable=False)
    company_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    industry: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    exchange: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    # Relationships
    indicator_values = relationship("IndicatorValueV2", back_populates="symbol")
    
    def __repr__(self) -> str:
        return f"<DimSymbol(id={self.symbol_id}, code={self.symbol_code})>"


class IndicatorConfigV2(Base):
    """Indicator configuration with metadata - V2 optimized."""
    
    __tablename__ = "indicator_config_v2"
    __table_args__ = (
        Index("idx_ind_config_v2_category", "category"),
        Index("idx_ind_config_v2_active", "is_active"),
        {"schema": "vni"}
    )
    
    indicator_id: Mapped[int] = mapped_column(SmallInteger, primary_key=True, autoincrement=True)
    indicator_code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    indicator_name: Mapped[str] = mapped_column(String(100), nullable=False)
    category: Mapped[str] = mapped_column(String(30), nullable=False)
    sub_category: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    data_type: Mapped[str] = mapped_column(String(10), default="numeric", nullable=False)
    value_range_min: Mapped[Optional[Decimal]] = mapped_column(DECIMAL(18, 6), nullable=True)
    value_range_max: Mapped[Optional[Decimal]] = mapped_column(DECIMAL(18, 6), nullable=True)
    calculation_params: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    min_periods: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    formula: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    interpretation_guide: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    # Relationships
    indicator_values = relationship("IndicatorValueV2", back_populates="indicator")
    
    def __repr__(self) -> str:
        return f"<IndicatorConfigV2(id={self.indicator_id}, code={self.indicator_code}, category={self.category})>"


class IndicatorValueV2(Base):
    """Optimized indicator values storage with integer foreign keys."""
    
    __tablename__ = "indicator_values_v2"
    __table_args__ = (
        Index("idx_ind_values_v2_symbol_date", "symbol_id", "date"),
        Index("idx_ind_values_v2_indicator_date", "indicator_id", "date"),
        Index("idx_ind_values_v2_date_symbol", "date", "symbol_id"),
        Index("idx_ind_values_v2_indicator_symbol", "indicator_id", "symbol_id"),
        {"schema": "vni"}
    )
    
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    symbol_id: Mapped[int] = mapped_column(
        SmallInteger, 
        ForeignKey("vni.dim_symbols.symbol_id", ondelete="CASCADE"),
        nullable=False
    )
    indicator_id: Mapped[int] = mapped_column(
        SmallInteger,
        ForeignKey("vni.indicator_config_v2.indicator_id", ondelete="CASCADE"),
        nullable=False
    )
    date: Mapped[date_type] = mapped_column(Date, nullable=False)
    value_numeric: Mapped[Optional[Decimal]] = mapped_column(DECIMAL(18, 6), nullable=True)
    calculated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Relationships
    symbol = relationship("DimSymbol", back_populates="indicator_values")
    indicator = relationship("IndicatorConfigV2", back_populates="indicator_values")
    
    def __repr__(self) -> str:
        return f"<IndicatorValueV2(symbol_id={self.symbol_id}, indicator_id={self.indicator_id}, date={self.date})>"


class DashboardView(Base):
    """Materialized view for fast dashboard queries - read-only."""
    
    __tablename__ = "mv_indicator_dashboard"
    __table_args__ = (
        Index("idx_mv_dashboard_symbol_date", "symbol", "date"),
        Index("idx_mv_dashboard_date", "date"),
        {"schema": "vni", "info": {"is_view": True}}
    )
    
    symbol: Mapped[str] = mapped_column(String(10), primary_key=True)
    date: Mapped[date_type] = mapped_column(Date, primary_key=True)
    
    # Trend indicators
    ema_20: Mapped[Optional[Decimal]] = mapped_column(DECIMAL(18, 6), nullable=True)
    ema_50: Mapped[Optional[Decimal]] = mapped_column(DECIMAL(18, 6), nullable=True)
    sma_20: Mapped[Optional[Decimal]] = mapped_column(DECIMAL(18, 6), nullable=True)
    
    # Momentum indicators
    rsi_14: Mapped[Optional[Decimal]] = mapped_column(DECIMAL(18, 6), nullable=True)
    macd: Mapped[Optional[Decimal]] = mapped_column(DECIMAL(18, 6), nullable=True)
    macd_signal: Mapped[Optional[Decimal]] = mapped_column(DECIMAL(18, 6), nullable=True)
    macd_histogram: Mapped[Optional[Decimal]] = mapped_column(DECIMAL(18, 6), nullable=True)
    stoch_k: Mapped[Optional[Decimal]] = mapped_column(DECIMAL(18, 6), nullable=True)
    stoch_d: Mapped[Optional[Decimal]] = mapped_column(DECIMAL(18, 6), nullable=True)
    
    # Volatility indicators
    atr_14: Mapped[Optional[Decimal]] = mapped_column(DECIMAL(18, 6), nullable=True)
    bb_upper: Mapped[Optional[Decimal]] = mapped_column(DECIMAL(18, 6), nullable=True)
    bb_middle: Mapped[Optional[Decimal]] = mapped_column(DECIMAL(18, 6), nullable=True)
    bb_lower: Mapped[Optional[Decimal]] = mapped_column(DECIMAL(18, 6), nullable=True)
    
    # Volume indicators
    obv: Mapped[Optional[Decimal]] = mapped_column(DECIMAL(18, 6), nullable=True)
    mfi_14: Mapped[Optional[Decimal]] = mapped_column(DECIMAL(18, 6), nullable=True)
    volume_sma_20: Mapped[Optional[Decimal]] = mapped_column(DECIMAL(18, 6), nullable=True)
    
    # ADX system
    adx_14: Mapped[Optional[Decimal]] = mapped_column(DECIMAL(18, 6), nullable=True)
    di_plus: Mapped[Optional[Decimal]] = mapped_column(DECIMAL(18, 6), nullable=True)
    di_minus: Mapped[Optional[Decimal]] = mapped_column(DECIMAL(18, 6), nullable=True)
    
    # SuperTrend
    supertrend: Mapped[Optional[Decimal]] = mapped_column(DECIMAL(18, 6), nullable=True)
    supertrend_direction: Mapped[Optional[Decimal]] = mapped_column(DECIMAL(18, 6), nullable=True)
    
    # Composite signals
    trend_strength: Mapped[Optional[Decimal]] = mapped_column(DECIMAL(18, 6), nullable=True)
    signal_confidence: Mapped[Optional[Decimal]] = mapped_column(DECIMAL(18, 6), nullable=True)
    risk_level: Mapped[Optional[Decimal]] = mapped_column(DECIMAL(18, 6), nullable=True)
    
    # Metadata
    last_calculated: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    def __repr__(self) -> str:
        return f"<DashboardView(symbol={self.symbol}, date={self.date})>"
