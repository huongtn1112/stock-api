"""
Data Validation & Quality Assurance Module.

This module provides comprehensive data validation and anomaly detection
for stock market data. Follows Google's best practices for data quality.

Principles:
- Single Responsibility: Each validator checks ONE thing
- Fail-fast: Return early on critical errors
- Logging: Detailed logs for debugging
- Extensible: Easy to add new validators

Author: Expert System
Version: 1.0.0
"""
import logging
from datetime import date, timedelta
from typing import List, Dict, Any, Tuple, Optional, Set
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)


class ValidationSeverity(Enum):
    """Severity levels for validation issues."""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


@dataclass
class ValidationIssue:
    """Represents a data quality issue."""
    severity: ValidationSeverity
    category: str
    message: str
    symbol: str
    date: Optional[date] = None
    details: Optional[Dict[str, Any]] = None


class DataValidator:
    """
    Comprehensive data validator for stock market data.
    
    This class implements multiple validation checks to ensure data quality:
    - Price sanity checks (no negative, no extreme jumps)
    - Volume validation (not zero on trading days)
    - Duplicate detection
    - Missing data detection
    - Statistical anomaly detection
    
    Usage:
        validator = DataValidator()
        issues = validator.validate_records(records, symbol)
        
        if any(i.severity == ValidationSeverity.CRITICAL for i in issues):
            raise ValueError("Critical data quality issues found")
    """
    
    def __init__(
        self,
        max_price_change_pct: float = 20.0,
        min_volume_threshold: int = 100,
        max_std_deviations: float = 5.0,
    ):
        """
        Initialize validator with thresholds.
        
        Args:
            max_price_change_pct: Maximum allowed daily price change (%)
            min_volume_threshold: Minimum volume for valid trading day
            max_std_deviations: Max standard deviations for outlier detection
        """
        self.max_price_change_pct = max_price_change_pct
        self.min_volume_threshold = min_volume_threshold
        self.max_std_deviations = max_std_deviations
    
    def validate_records(
        self,
        records: List[Dict[str, Any]],
        symbol: str,
    ) -> List[ValidationIssue]:
        """
        Run all validation checks on a list of records.
        
        Args:
            records: List of OHLCV dictionaries
            symbol: Stock symbol
            
        Returns:
            List of validation issues found
        """
        issues = []
        
        if not records:
            issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                category="empty_data",
                message="No records to validate",
                symbol=symbol,
            ))
            return issues
        
        # Sort by date for sequential checks
        sorted_records = sorted(records, key=lambda x: x.get('date', ''))
        
        # Run all validators
        issues.extend(self._check_price_sanity(sorted_records, symbol))
        issues.extend(self._check_volume_validity(sorted_records, symbol))
        issues.extend(self._check_duplicates(sorted_records, symbol))
        issues.extend(self._check_ohlc_consistency(sorted_records, symbol))
        issues.extend(self._check_price_continuity(sorted_records, symbol))
        issues.extend(self._check_statistical_anomalies(sorted_records, symbol))
        
        # Log summary
        critical_count = sum(1 for i in issues if i.severity == ValidationSeverity.CRITICAL)
        error_count = sum(1 for i in issues if i.severity == ValidationSeverity.ERROR)
        warning_count = sum(1 for i in issues if i.severity == ValidationSeverity.WARNING)
        
        if critical_count > 0:
            logger.error(f"❌ {symbol}: {critical_count} CRITICAL issues found")
        if error_count > 0:
            logger.warning(f"⚠️  {symbol}: {error_count} errors, {warning_count} warnings")
        elif warning_count > 0:
            logger.info(f"ℹ️  {symbol}: {warning_count} warnings")
        else:
            logger.debug(f"✅ {symbol}: All validations passed")
        
        return issues
    
    def _check_price_sanity(
        self,
        records: List[Dict[str, Any]],
        symbol: str,
    ) -> List[ValidationIssue]:
        """Check for negative or zero prices."""
        issues = []
        
        for record in records:
            record_date = record.get('date')
            
            for field in ['open', 'high', 'low', 'close']:
                value = record.get(field)
                
                if value is None:
                    issues.append(ValidationIssue(
                        severity=ValidationSeverity.ERROR,
                        category="missing_price",
                        message=f"Missing {field} price",
                        symbol=symbol,
                        date=record_date,
                    ))
                elif value <= 0:
                    issues.append(ValidationIssue(
                        severity=ValidationSeverity.CRITICAL,
                        category="invalid_price",
                        message=f"Invalid {field} price: {value}",
                        symbol=symbol,
                        date=record_date,
                        details={field: value},
                    ))
        
        return issues
    
    def _check_volume_validity(
        self,
        records: List[Dict[str, Any]],
        symbol: str,
    ) -> List[ValidationIssue]:
        """Check for zero or suspicious volume."""
        issues = []
        
        for record in records:
            volume = record.get('volume')
            record_date = record.get('date')
            
            if volume is None:
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    category="missing_volume",
                    message="Missing volume data",
                    symbol=symbol,
                    date=record_date,
                ))
            elif volume == 0:
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    category="zero_volume",
                    message="Zero volume on trading day",
                    symbol=symbol,
                    date=record_date,
                ))
            elif volume < self.min_volume_threshold:
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.INFO,
                    category="low_volume",
                    message=f"Unusually low volume: {volume}",
                    symbol=symbol,
                    date=record_date,
                    details={"volume": volume},
                ))
        
        return issues
    
    def _check_duplicates(
        self,
        records: List[Dict[str, Any]],
        symbol: str,
    ) -> List[ValidationIssue]:
        """Check for duplicate dates."""
        issues = []
        seen_dates: Set[str] = set()
        
        for record in records:
            record_date = record.get('date')
            
            if record_date in seen_dates:
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.CRITICAL,
                    category="duplicate_date",
                    message=f"Duplicate record for date: {record_date}",
                    symbol=symbol,
                    date=record_date,
                ))
            else:
                seen_dates.add(record_date)
        
        return issues
    
    def _check_ohlc_consistency(
        self,
        records: List[Dict[str, Any]],
        symbol: str,
    ) -> List[ValidationIssue]:
        """
        Check OHLC relationships with tolerance for rounding.
        
        In real-world Vietnam stock data:
        - Close price may be rounded (68.34 → 68.00)
        - ATC/ATO auctions can cause close < low
        - Tolerance: 2% for soft violations, 10% for critical
        """
        issues = []
        
        for record in records:
            open_price = record.get('open')
            high = record.get('high')
            low = record.get('low')
            close = record.get('close')
            record_date = record.get('date')
            
            # Skip if missing data
            if None in [open_price, high, low, close]:
                continue
            
            # CRITICAL: High should be >= Low (with 2% tolerance)
            if high < low * 0.98:  # Allow 2% rounding error
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.CRITICAL,
                    category="ohlc_violation",
                    message=f"High ({high}) significantly < Low ({low})",
                    symbol=symbol,
                    date=record_date,
                    details={"high": high, "low": low},
                ))
            
            # WARNING: High should be >= Open and Close (with tolerance)
            # Allow small violations due to rounding
            if high < open_price * 0.95 or high < close * 0.95:
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    category="ohlc_soft_violation",
                    message=f"High ({high}) not highest (Open: {open_price}, Close: {close})",
                    symbol=symbol,
                    date=record_date,
                ))
            
            # INFO: Low violations are common due to close price rounding
            # Only flag if severe (>10% difference)
            if low > open_price * 1.1 or low > close * 1.1:
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    category="ohlc_soft_violation",
                    message=f"Low ({low}) significantly higher than Open/Close",
                    symbol=symbol,
                    date=record_date,
                ))
        
        return issues
    
    def _check_price_continuity(
        self,
        records: List[Dict[str, Any]],
        symbol: str,
    ) -> List[ValidationIssue]:
        """Check for extreme price jumps between consecutive days."""
        issues = []
        
        for i in range(1, len(records)):
            prev_record = records[i - 1]
            curr_record = records[i]
            
            prev_close = prev_record.get('close')
            curr_close = curr_record.get('close')
            curr_date = curr_record.get('date')
            
            if prev_close and curr_close and prev_close > 0:
                price_change_pct = abs((curr_close - prev_close) / prev_close * 100)
                
                if price_change_pct > self.max_price_change_pct:
                    issues.append(ValidationIssue(
                        severity=ValidationSeverity.WARNING,
                        category="price_jump",
                        message=f"Large price change: {price_change_pct:.2f}%",
                        symbol=symbol,
                        date=curr_date,
                        details={
                            "prev_close": prev_close,
                            "curr_close": curr_close,
                            "change_pct": price_change_pct,
                        },
                    ))
        
        return issues
    
    def _check_statistical_anomalies(
        self,
        records: List[Dict[str, Any]],
        symbol: str,
    ) -> List[ValidationIssue]:
        """Detect statistical outliers using z-score."""
        issues = []
        
        if len(records) < 30:
            # Not enough data for statistical analysis
            return issues
        
        # Calculate daily returns
        returns = []
        for i in range(1, len(records)):
            prev_close = records[i - 1].get('close')
            curr_close = records[i].get('close')
            
            if prev_close and curr_close and prev_close > 0:
                ret = (curr_close - prev_close) / prev_close
                returns.append((i, ret))
        
        if len(returns) < 30:
            return issues
        
        # Calculate mean and std
        returns_values = [r[1] for r in returns]
        mean = sum(returns_values) / len(returns_values)
        variance = sum((x - mean) ** 2 for x in returns_values) / len(returns_values)
        std_dev = variance ** 0.5
        
        # Find outliers
        for idx, ret in returns:
            if std_dev > 0:
                z_score = abs((ret - mean) / std_dev)
                
                if z_score > self.max_std_deviations:
                    record = records[idx]
                    issues.append(ValidationIssue(
                        severity=ValidationSeverity.INFO,
                        category="statistical_outlier",
                        message=f"Unusual return: {ret*100:.2f}% (z-score: {z_score:.2f})",
                        symbol=symbol,
                        date=record.get('date'),
                        details={
                            "return": ret * 100,
                            "z_score": z_score,
                        },
                    ))
        
        return issues


def validate_and_filter(
    records: List[Dict[str, Any]],
    symbol: str,
    fail_on_critical: bool = True,
) -> Tuple[List[Dict[str, Any]], List[ValidationIssue]]:
    """
    Validate records and optionally filter out invalid ones.
    
    This is a convenience function that combines validation and filtering.
    
    Args:
        records: List of OHLCV dictionaries
        symbol: Stock symbol
        fail_on_critical: If True, raise exception on critical issues
        
    Returns:
        Tuple of (validated_records, issues)
        
    Raises:
        ValueError: If critical issues found and fail_on_critical=True
    """
    validator = DataValidator()
    issues = validator.validate_records(records, symbol)
    
    # Check for critical issues
    critical_issues = [i for i in issues if i.severity == ValidationSeverity.CRITICAL]
    
    if critical_issues and fail_on_critical:
        critical_messages = '\n'.join(f"  - {i.message}" for i in critical_issues[:5])
        raise ValueError(
            f"Critical data quality issues for {symbol}:\n{critical_messages}"
        )
    
    # Filter out records with critical issues (if not failing)
    if critical_issues and not fail_on_critical:
        bad_dates = {i.date for i in critical_issues if i.date}
        filtered_records = [r for r in records if r.get('date') not in bad_dates]
        
        logger.warning(
            f"Filtered out {len(records) - len(filtered_records)} "
            f"records with critical issues for {symbol}"
        )
        
        return filtered_records, issues
    
    return records, issues


# Example usage
if __name__ == "__main__":
    # Test data
    test_records = [
        {
            'symbol': 'VNM',
            'date': '2025-10-01',
            'open': 60.0,
            'high': 61.0,
            'low': 59.5,
            'close': 60.5,
            'volume': 1000000,
        },
        {
            'symbol': 'VNM',
            'date': '2025-10-02',
            'open': 60.5,
            'high': 62.0,
            'low': 60.0,
            'close': 61.5,
            'volume': 1500000,
        },
        # Bad record: high < low
        {
            'symbol': 'VNM',
            'date': '2025-10-03',
            'open': 61.5,
            'high': 60.0,  # Wrong!
            'low': 62.0,    # Wrong!
            'close': 61.0,
            'volume': 2000000,
        },
    ]
    
    validator = DataValidator()
    issues = validator.validate_records(test_records, 'VNM')
    
    print(f"Found {len(issues)} issues:")
    for issue in issues:
        print(f"  [{issue.severity.value}] {issue.category}: {issue.message}")
