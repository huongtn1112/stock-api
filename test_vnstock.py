#!/usr/bin/env python3
"""Test vnstock library"""
import sys
sys.path.insert(0, '/home/huongtn/git/stock-api')

from vnstock import Vnstock

print("Testing vnstock 3.x...")
print("=" * 60)

# Initialize
stock = Vnstock().stock(symbol='FPT', source='VCI')
print(f"✅ Initialized Vnstock for FPT")

# Fetch data
print("\nFetching historical data (2024-10-01 to 2024-10-10)...")
df = stock.quote.history(start='2024-10-01', end='2024-10-10', interval='1D')

print(f"Shape: {df.shape}")
print(f"Columns: {df.columns.tolist()}")
print("\nSample data:")
print(df.head(3).to_string())

print("\n" + "=" * 60)
print("✅ vnstock is working!")
