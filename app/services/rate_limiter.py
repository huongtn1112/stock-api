"""Rate limiter for API calls to prevent throttling."""
import asyncio
import time
from typing import Dict, Optional
from collections import deque
import logging

logger = logging.getLogger(__name__)


class RateLimiter:
    """
    Rate limiter để kiểm soát số lượng requests.
    
    Dùng token bucket algorithm.
    """
    
    def __init__(
        self,
        max_requests: int = 10,
        time_window: float = 60.0,  # seconds
        min_interval: float = 2.0    # seconds between requests
    ):
        """
        Initialize rate limiter.
        
        Args:
            max_requests: Số requests tối đa trong time_window
            time_window: Khoảng thời gian (giây)
            min_interval: Khoảng cách tối thiểu giữa 2 requests liên tiếp
        """
        self.max_requests = max_requests
        self.time_window = time_window
        self.min_interval = min_interval
        
        self.requests: deque = deque()
        self.last_request_time: float = 0
        self._lock = asyncio.Lock()
    
    async def acquire(self, symbol: Optional[str] = None):
        """
        Đợi cho đến khi có thể thực hiện request.
        
        Args:
            symbol: Tên symbol (for logging)
        """
        async with self._lock:
            now = time.time()
            
            # Remove old requests outside time window
            while self.requests and now - self.requests[0] > self.time_window:
                self.requests.popleft()
            
            # Check if we've hit the rate limit
            if len(self.requests) >= self.max_requests:
                # Tính thời gian phải đợi
                oldest = self.requests[0]
                wait_time = self.time_window - (now - oldest)
                
                if wait_time > 0:
                    log_symbol = f" for {symbol}" if symbol else ""
                    logger.warning(
                        f"⏱️  Rate limit reached{log_symbol}. "
                        f"Waiting {wait_time:.1f}s..."
                    )
                    await asyncio.sleep(wait_time)
                    now = time.time()
                
                # Remove oldest request
                self.requests.popleft()
            
            # Check minimum interval between requests
            time_since_last = now - self.last_request_time
            if time_since_last < self.min_interval:
                wait_time = self.min_interval - time_since_last
                log_symbol = f" for {symbol}" if symbol else ""
                logger.debug(f"⏸️  Delay {wait_time:.1f}s{log_symbol}")
                await asyncio.sleep(wait_time)
                now = time.time()
            
            # Record this request
            self.requests.append(now)
            self.last_request_time = now
    
    def get_stats(self) -> Dict[str, any]:
        """Get rate limiter statistics."""
        now = time.time()
        # Count recent requests
        recent = [r for r in self.requests if now - r < self.time_window]
        
        return {
            "max_requests": self.max_requests,
            "time_window": self.time_window,
            "min_interval": self.min_interval,
            "recent_requests": len(recent),
            "available_slots": self.max_requests - len(recent),
            "last_request_ago": now - self.last_request_time if self.last_request_time else None
        }


# Global rate limiter instances
# VNStock API limits (conservative values for free tier)
vnstock_rate_limiter = RateLimiter(
    max_requests=10,      # 10 requests per minute
    time_window=60.0,     # 1 minute
    min_interval=3.0      # 3 seconds between requests
)

# Intraday data rate limiter (more strict)
intraday_rate_limiter = RateLimiter(
    max_requests=5,       # 5 requests per minute
    time_window=60.0,
    min_interval=5.0      # 5 seconds between requests
)
