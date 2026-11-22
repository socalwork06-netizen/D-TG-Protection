"""
╔══════════════════════════════════════════════════╗
║   Abuse Protection Bot v1.4 — Outer Middleware   ║
║   हर ग्रुप मैसेज पर abuse + 18+ scan चलाता है  ║
╚══════════════════════════════════════════════════╝
"""

import logging
from typing import Callable, Dict, Any, Awaitable

from aiogram import BaseMiddleware, Bot
from aiogram.types import Message

from handlers.abuse_filter import process_message_for_abuse

logger = logging.getLogger(__name__)


class ProtectionMiddleware(BaseMiddleware):

    async def __call__(
        self,
        handler: Callable[[Message, Dict[str, Any]], Awaitable[Any]],
        event: Message,
        data: Dict[str, Any]
    ) -> Any:
        # केवल group/supergroup messages
        if not isinstance(event, Message):
            return await handler(event, data)
        if event.chat.type not in ("group", "supergroup"):
            return await handler(event, data)
        # बॉट के खुद के messages skip करें
        if not event.from_user or event.from_user.is_bot:
            return await handler(event, data)

        bot: Bot = data["bot"]

        # Abuse + 18+ scan चलाएं
        try:
            blocked = await process_message_for_abuse(bot, event)
            if blocked:
                return  # Message blocked — handlers को forward न करें
        except Exception as e:
            logger.error(f"ProtectionMiddleware error: {e}", exc_info=True)

        return await handler(event, data)
