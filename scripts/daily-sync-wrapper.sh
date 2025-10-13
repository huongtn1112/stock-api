#!/bin/bash

###############################################################################
# Daily Stock Sync Wrapper Script
# Purpose: Call /v1/sync/batch-today with health check and retry logic
# Usage: ./daily-sync-wrapper.sh
# Cron: 45 15 * * 1-5 /path/to/daily-sync-wrapper.sh >> /var/log/stock-sync.log 2>&1
###############################################################################

# Configuration
API_URL="${API_URL:-http://localhost:8000}"
MAX_RETRIES=3
RETRY_DELAY=30
TIMEOUT=10

# Colors for output
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Logging function
log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1"
}

log_success() {
    echo -e "${GREEN}[$(date '+%Y-%m-%d %H:%M:%S')] ✅ $1${NC}"
}

log_error() {
    echo -e "${RED}[$(date '+%Y-%m-%d %H:%M:%S')] ❌ $1${NC}"
}

log_warning() {
    echo -e "${YELLOW}[$(date '+%Y-%m-%d %H:%M:%S')] ⚠️  $1${NC}"
}

# Check if jq is installed
if ! command -v jq &> /dev/null; then
    log_error "jq is not installed. Please install: sudo apt-get install jq"
    exit 1
fi

# Step 1: Health Check
log "Starting daily stock sync process..."
log "API URL: $API_URL"

HEALTH_RESPONSE=$(curl -s -f -m $TIMEOUT "$API_URL/health" 2>&1)
HEALTH_EXIT_CODE=$?

if [ $HEALTH_EXIT_CODE -ne 0 ]; then
    log_error "Server is not healthy or unreachable"
    log_error "Health check response: $HEALTH_RESPONSE"
    exit 1
fi

HEALTH_STATUS=$(echo "$HEALTH_RESPONSE" | jq -r '.status' 2>/dev/null)
if [ "$HEALTH_STATUS" != "ok" ]; then
    log_error "Server health check failed. Status: $HEALTH_STATUS"
    exit 1
fi

log_success "Server health check passed"

# Step 2: Call /batch-today with retry logic
RETRY_COUNT=0
SUCCESS=false

while [ $RETRY_COUNT -lt $MAX_RETRIES ]; do
    log "Attempt $((RETRY_COUNT + 1))/$MAX_RETRIES - Calling /v1/sync/batch-today..."
    
    # Call API and capture both response and HTTP code
    RESPONSE=$(curl -s -w "\n%{http_code}" -m $TIMEOUT "$API_URL/v1/sync/batch-today" 2>&1)
    CURL_EXIT_CODE=$?
    
    if [ $CURL_EXIT_CODE -ne 0 ]; then
        log_error "curl command failed with exit code $CURL_EXIT_CODE"
        log_error "Response: $RESPONSE"
        RETRY_COUNT=$((RETRY_COUNT + 1))
        
        if [ $RETRY_COUNT -lt $MAX_RETRIES ]; then
            log_warning "Retrying in $RETRY_DELAY seconds..."
            sleep $RETRY_DELAY
        fi
        continue
    fi
    
    # Parse HTTP code (last line) and body (everything else)
    HTTP_CODE=$(echo "$RESPONSE" | tail -n1)
    BODY=$(echo "$RESPONSE" | head -n-1)
    
    if [ "$HTTP_CODE" = "200" ]; then
        # Parse JSON response
        STATUS=$(echo "$BODY" | jq -r '.status' 2>/dev/null)
        DATE=$(echo "$BODY" | jq -r '.date' 2>/dev/null)
        SCOPE=$(echo "$BODY" | jq -r '.scope' 2>/dev/null)
        
        if [ "$STATUS" = "accepted" ]; then
            log_success "Sync started successfully"
            log "  - Date: $DATE"
            log "  - Scope: $SCOPE"
            log "  - Response: $BODY"
            SUCCESS=true
            break
        else
            log_error "API returned unexpected status: $STATUS"
            log_error "Response: $BODY"
        fi
    else
        log_error "HTTP request failed with code: $HTTP_CODE"
        log_error "Response: $BODY"
    fi
    
    RETRY_COUNT=$((RETRY_COUNT + 1))
    
    if [ $RETRY_COUNT -lt $MAX_RETRIES ]; then
        log_warning "Retrying in $RETRY_DELAY seconds..."
        sleep $RETRY_DELAY
    fi
done

# Step 3: Final Result
if [ "$SUCCESS" = true ]; then
    log_success "Daily sync process completed successfully"
    log "Check Telegram for completion notification (usually within 1-2 minutes)"
    exit 0
else
    log_error "Daily sync process failed after $MAX_RETRIES attempts"
    log_error "Please check:"
    log_error "  1. Server logs: journalctl -u stock-api -n 50"
    log_error "  2. Database connection"
    log_error "  3. vnstock API availability"
    exit 1
fi
