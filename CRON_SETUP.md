# Stock Sync Cron Jobs

## 📅 Daily EOD Sync (15:45)
```cron
# /etc/cron.d/stock-sync-daily
45 15 * * 1-5 /home/huongtn/git/stock-api/scripts/daily-sync-wrapper.sh >> /var/log/stock-sync-daily.log 2>&1
```

## 📅 Weekly Full Sync (Sunday 02:00)
```cron
# /etc/cron.d/stock-sync-weekly
0 2 * * 0 curl -s http://localhost:8000/v1/sync/batch-daily >> /var/log/stock-sync-weekly.log 2>&1
```

## 📅 Daily Indicators Calculation (16:00)
```cron
# /etc/cron.d/stock-indicators-daily
0 16 * * 1-5 curl -s -X POST http://localhost:8000/v1/indicators/calculate-daily >> /var/log/stock-indicators.log 2>&1
```

## 🔧 Setup Instructions

### Option 1: Cron.d (Recommended)
```bash
# Create cron file
sudo tee /etc/cron.d/stock-api << 'EOF'
# Daily EOD sync at 15:45 (Mon-Fri)
45 15 * * 1-5 huongtn /home/huongtn/git/stock-api/scripts/daily-sync-wrapper.sh >> /var/log/stock-sync-daily.log 2>&1

# Weekly full sync at 02:00 Sunday
0 2 * * 0 huongtn curl -s http://localhost:8000/v1/sync/batch-daily >> /var/log/stock-sync-weekly.log 2>&1

# Daily indicators at 16:00 (Mon-Fri)
0 16 * * 1-5 huongtn curl -s -X POST http://localhost:8000/v1/indicators/calculate-daily >> /var/log/stock-indicators.log 2>&1
EOF

# Set permissions
sudo chmod 644 /etc/cron.d/stock-api

# Create log files
sudo touch /var/log/stock-sync-daily.log /var/log/stock-sync-weekly.log /var/log/stock-indicators.log
sudo chown huongtn:huongtn /var/log/stock-sync-*.log /var/log/stock-indicators.log

# Verify
crontab -l  # Should NOT see these (they're in cron.d)
ls -la /etc/cron.d/stock-api
```

### Option 2: User Crontab
```bash
# Edit crontab
crontab -e

# Add these lines:
45 15 * * 1-5 /home/huongtn/git/stock-api/scripts/daily-sync-wrapper.sh >> /var/log/stock-sync-daily.log 2>&1
0 2 * * 0 curl -s http://localhost:8000/v1/sync/batch-daily >> /var/log/stock-sync-weekly.log 2>&1
0 16 * * 1-5 curl -s -X POST http://localhost:8000/v1/indicators/calculate-daily >> /var/log/stock-indicators.log 2>&1

# Verify
crontab -l
```

### Option 3: Systemd Timers (Modern)
```bash
# Daily sync service
sudo tee /etc/systemd/system/stock-sync-daily.service << 'EOF'
[Unit]
Description=Daily Stock Data Sync
After=network.target

[Service]
Type=oneshot
User=huongtn
ExecStart=/home/huongtn/git/stock-api/scripts/daily-sync-wrapper.sh
StandardOutput=journal
StandardError=journal
EOF

# Daily sync timer
sudo tee /etc/systemd/system/stock-sync-daily.timer << 'EOF'
[Unit]
Description=Daily Stock Sync Timer

[Timer]
OnCalendar=Mon-Fri 15:45:00 Asia/Ho_Chi_Minh
Persistent=true

[Install]
WantedBy=timers.target
EOF

# Enable and start
sudo systemctl daemon-reload
sudo systemctl enable stock-sync-daily.timer
sudo systemctl start stock-sync-daily.timer

# Verify
systemctl status stock-sync-daily.timer
systemctl list-timers stock-sync-daily.timer
```

## 📊 Monitoring

### Check logs
```bash
# Today's sync log
tail -f /var/log/stock-sync-daily.log

# Weekly sync log
tail -f /var/log/stock-sync-weekly.log

# Indicators log
tail -f /var/log/stock-indicators.log

# All logs
multitail /var/log/stock-sync-*.log /var/log/stock-indicators.log
```

### Check last run
```bash
# Via cron logs
grep "stock-sync" /var/log/syslog | tail -n 10

# Via systemd
journalctl -u stock-sync-daily.service -n 20

# Via custom logs
ls -lth /var/log/stock-sync*.log | head -n 3
```

## 🧪 Testing

### Test daily sync manually
```bash
# Run wrapper script
/home/huongtn/git/stock-api/scripts/daily-sync-wrapper.sh

# Expected output:
# [2025-10-13 15:45:00] Starting daily stock sync process...
# [2025-10-13 15:45:01] ✅ Server health check passed
# [2025-10-13 15:45:02] ✅ Sync started successfully
```

### Test cron schedule (without waiting)
```bash
# Test what cron would run
run-parts --test /etc/cron.d/

# Force run cron job
sudo run-parts /etc/cron.d/

# Or use at command
echo "/home/huongtn/git/stock-api/scripts/daily-sync-wrapper.sh" | at now + 1 minute
```

## ⏰ Recommended Schedule

```
15:30 - Thị trường đóng cửa
15:45 - Cron: daily-sync-wrapper.sh (sync today's data)
15:46 - Background: vnstock API calls (3 workers)
15:47 - Telegram: "✅ Synced 70 symbols"
16:00 - Cron: calculate-daily (tính indicators)
16:01 - Background: Calculate 35 indicators × 70 symbols
16:03 - Telegram: "✅ Calculated indicators for 70 symbols"

Sunday 02:00 - Cron: batch-daily (backfill 90 days nếu có gaps)
```

## 🚨 Troubleshooting

### Cron not running
```bash
# Check cron service
sudo systemctl status cron

# Check cron is enabled
sudo systemctl is-enabled cron

# Restart cron
sudo systemctl restart cron

# Check user's cron jobs
crontab -l

# Check system-wide cron
ls -la /etc/cron.d/
```

### Script not executable
```bash
chmod +x /home/huongtn/git/stock-api/scripts/daily-sync-wrapper.sh
```

### Logs not created
```bash
# Create log directory
sudo mkdir -p /var/log

# Create log files with proper permissions
sudo touch /var/log/stock-sync-daily.log
sudo chown huongtn:huongtn /var/log/stock-sync-daily.log
```

### Environment variables not loaded
```bash
# For cron.d: specify full paths
# For user crontab: add at top
SHELL=/bin/bash
PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
```

---

**Setup Date**: 2025-10-13  
**Location**: Vietnam (Asia/Ho_Chi_Minh timezone)  
**Trading Days**: Monday - Friday (exclude weekends and holidays)
