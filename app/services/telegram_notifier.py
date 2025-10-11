"""Telegram notification module for stock sync alerts."""
import logging
from typing import Optional, Dict, Any
import aiohttp
import json
from datetime import datetime

logger = logging.getLogger(__name__)


class TelegramNotifier:
    """Telegram notification service for stock sync operations."""

    def __init__(self, bot_token: str, chat_id: str):
        """
        Initialize Telegram notifier.

        Args:
            bot_token: Telegram bot token from BotFather
            chat_id: Chat ID (negative for groups)
        """
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.base_url = f"https://api.telegram.org/bot{bot_token}"

    async def send_message(self, message: str, parse_mode: str = "Markdown") -> bool:
        """
        Send message to Telegram chat.

        Args:
            message: Message content
            parse_mode: Parse mode (Markdown, HTML, etc.)

        Returns:
            True if successful, False otherwise
        """
        try:
            url = f"{self.base_url}/sendMessage"
            payload = {
                "chat_id": self.chat_id,
                "text": message,
                "parse_mode": parse_mode,
                "disable_web_page_preview": True
            }

            async with aiohttp.ClientSession() as session:
                async with session.post(url, json=payload) as response:
                    if response.status == 200:
                        logger.info("✅ Telegram notification sent successfully")
                        return True
                    else:
                        error_data = await response.text()
                        logger.error(f"❌ Telegram API error: {response.status} - {error_data}")
                        return False

        except Exception as e:
            logger.error(f"❌ Failed to send Telegram notification: {e}")
            return False

    async def send_sync_success_notification(self, summary: Dict[str, Any]) -> bool:
        """
        Send success notification for batch sync completion.

        Args:
            summary: Sync summary data

        Returns:
            True if notification sent successfully
        """
        try:
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            message = f"""🚀 **Stock Sync Completed Successfully**

📅 **Time:** {timestamp}
📊 **Summary:**
• Total Symbols: `{summary.get('total_symbols', 'N/A')}`
• Success: `{summary.get('success', 'N/A')}` ✅
• Errors: `{summary.get('errors', 'N/A')}` ❌
• No Data: `{summary.get('no_data', 'N/A')}` 📭
• Up to Date: `{summary.get('up_to_date', 'N/A')}` 🔄
• Skipped Old: `{summary.get('skipped_old', 'N/A')}` ⏭️

💾 **Records Inserted:** `{summary.get('total_records_inserted', 'N/A')}`
📈 **Success Rate:** `{summary.get('success_rate', 'N/A')}`
📊 **Avg Records/Symbol:** `{summary.get('avg_records_per_symbol', 'N/A'):.1f}`

📅 **Date Range:** {summary.get('date_range', {}).get('from', 'N/A')} → {summary.get('date_range', {}).get('to', 'N/A')}

⚡ **Optimization:** Parallel processing with {summary.get('optimization', {}).get('max_workers', 'N/A')} workers"""

            return await self.send_message(message)

        except Exception as e:
            logger.error(f"❌ Failed to create success notification: {e}")
            return False

    async def send_sync_error_notification(self, error_message: str, details: Optional[Dict[str, Any]] = None) -> bool:
        """
        Send error notification for sync failures.

        Args:
            error_message: Main error message
            details: Additional error details

        Returns:
            True if notification sent successfully
        """
        try:
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            message = f"""🚨 **Stock Sync Failed**

📅 **Time:** {timestamp}
❌ **Error:** {error_message}

📋 **Details:**
• Status: Failed
• Endpoint: `/v1/sync/batch-daily`
• Timestamp: {timestamp}"""

            if details:
                # Add some key details if available
                if 'summary' in details:
                    summary = details['summary']
                    message += f"""

📊 **Partial Summary:**
• Total Symbols: `{summary.get('total_symbols', 'N/A')}`
• Success: `{summary.get('success', 'N/A')}`
• Errors: `{summary.get('errors', 'N/A')}`"""

            message += f"""

🔧 **Action Required:** Check server logs for detailed error information.
📞 **Contact:** System Administrator"""

            return await self.send_message(message)

        except Exception as e:
            logger.error(f"❌ Failed to create error notification: {e}")
            return False

    async def send_test_notification(self) -> bool:
        """
        Send test notification to verify configuration.

        Returns:
            True if test notification sent successfully
        """
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        message = f"""🧪 **Telegram Notification Test**

📅 **Time:** {timestamp}
✅ **Status:** Configuration OK
🤖 **Bot:** Connected and ready
📢 **Chat ID:** {self.chat_id}

This is a test message to verify Telegram notifications are working correctly."""

        return await self.send_message(message)


# Global notifier instance
_telegram_notifier: Optional[TelegramNotifier] = None


def get_telegram_notifier() -> Optional[TelegramNotifier]:
    """Get the global Telegram notifier instance."""
    return _telegram_notifier


def init_telegram_notifier(bot_token: str, chat_id: str) -> TelegramNotifier:
    """
    Initialize the global Telegram notifier.

    Args:
        bot_token: Telegram bot token
        chat_id: Chat ID for notifications

    Returns:
        Configured TelegramNotifier instance
    """
    global _telegram_notifier
    _telegram_notifier = TelegramNotifier(bot_token, chat_id)
    logger.info("✅ Telegram notifier initialized")
    return _telegram_notifier