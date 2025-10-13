# ✅ ĐÃ FIX & TỐI ƯU - Backdate Script

## 🐛 Lỗi đã fix

**Lỗi ban đầu:**
```
ERROR: column "stock_config.symbol" must appear in the GROUP BY clause 
or be used in an aggregate function
```

**Nguyên nhân:** SQL query sai - `ORDER BY` không thể dùng với `STRING_AGG` khi không có `GROUP BY`.

**Fix:**
```sql
-- OLD (sai):
SELECT STRING_AGG(symbol, ',') FROM ... ORDER BY symbol;

-- NEW (đúng):
SELECT STRING_AGG(symbol, ',' ORDER BY symbol) FROM ...;
```

---

## ✨ Tối ưu đã thêm

### 1. Command Line Arguments
```bash
./scripts/backdate_3years.sh --help
./scripts/backdate_3years.sh --auto              # Skip confirmation
./scripts/backdate_3years.sh --batch 20          # Custom batch size
./scripts/backdate_3years.sh --lookback 90       # 90 days instead of 3 years
```

### 2. Health Check
- ✅ Kiểm tra API trước khi chạy
- ✅ Exit nếu server không respond

### 3. Progress Bar
```
📦 Batch 5/31 (3 symbols) [16%] [########                  ]
```

### 4. Better Error Handling
- ✅ Show failed symbols trong mỗi batch
- ✅ Parse error messages from API
- ✅ Total success/failed symbols count

### 5. Enhanced Summary
```
📊 SUMMARY
Total Symbols: 92
  - Successful: 90
  - Failed: 2

Total Batches: 31
  - Successful: 30
  - Failed: 1

Total Duration: 5m 23s
Average: 10s per batch
```

---

## 🧪 Test Script

**Quick test (7 days, 5 symbols):**
```bash
./scripts/test_backdate.sh
```

**Manual test:**
```bash
# Test with 3 symbols, 7 days
./scripts/backdate_3years.sh --auto --batch 3 --lookback 7
```

---

## 🚀 Chạy Production

### Option 1: Full auto (recommended)
```bash
./scripts/backdate_3years.sh --auto
```

### Option 2: Interactive (with confirmation)
```bash
./scripts/backdate_3years.sh
```

### Option 3: Custom settings
```bash
# 90 days, batch 20 symbols
./scripts/backdate_3years.sh --auto --batch 20 --lookback 90
```

---

## 📊 Test Results (7 days, batch 3)

```
✅ Found 92 active symbols
📦 Processing 31 batches

Batch 1/31: ACB,ACV,ANV → ✅ 3/3 success (1.7s)
Batch 2/31: BCM,BID,BMP → ✅ 3/3 success (1.7s)
Batch 3/31: BSI,BSR,C4G → ✅ 3/3 success (1.7s)
...

🎉 ALL SYMBOLS COMPLETED SUCCESSFULLY!
```

---

## ⏱️ Estimated Time

| Scenario | Symbols | Lookback | Batches | Time |
|----------|---------|----------|---------|------|
| **Quick Test** | 5 | 7 days | 3 | ~30s |
| **1 Month** | 92 | 30 days | 10 | ~2m |
| **3 Months** | 92 | 90 days | 10 | ~5m |
| **1 Year** | 92 | 365 days | 10 | ~15m |
| **3 Years** | 92 | 1095 days | 10 | **~30-45m** |

---

## 🎯 Recommended Workflow

### Step 1: Quick Test
```bash
./scripts/test_backdate.sh
```

### Step 2: Verify Database
```bash
psql "postgres://app:AVNS_jH9k03rs5ef6FzZG0Qc@api-trade-huongtr1112.b.aivencloud.com:22198/app?sslmode=require" \
  -c "SELECT COUNT(*) as records, COUNT(DISTINCT symbol) as symbols FROM vni.indicator_values;"
```

### Step 3: Run Full 3-Year Backdate
```bash
# Run during off-peak hours (2AM-6AM)
./scripts/backdate_3years.sh --auto
```

### Step 4: Monitor Progress
```bash
# In another terminal
watch -n 10 'psql "..." -c "SELECT COUNT(*), COUNT(DISTINCT symbol) FROM vni.indicator_values;"'
```

---

## 💡 Tips

### 1. Run in tmux/screen
```bash
# Start tmux session
tmux new -s backdate

# Run script
./scripts/backdate_3years.sh --auto

# Detach: Ctrl+B then D
# Reattach: tmux attach -t backdate
```

### 2. Save output to log
```bash
./scripts/backdate_3years.sh --auto 2>&1 | tee backdate_$(date +%Y%m%d_%H%M%S).log
```

### 3. Run with nohup (background)
```bash
nohup ./scripts/backdate_3years.sh --auto > backdate.log 2>&1 &
tail -f backdate.log
```

---

## ✅ Next Steps

1. **Test script:** `./scripts/test_backdate.sh` ✅
2. **Verify results:** Check database
3. **Run full backdate:** `./scripts/backdate_3years.sh --auto`
4. **Setup cron:** Daily calculation at 18:00

**Ready to go!** 🚀
