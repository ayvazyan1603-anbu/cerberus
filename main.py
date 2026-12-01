import logging
import os
import discord
from discord.ext import commands
from dotenv import load_dotenv

from bot.cogs.rooms import PrivateRoomsCog
from bot.config import DB_PATH
from bot.database import Database
from bot.emojis import EmojiStore
from bot.views import ControlPanelView

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger("private_rooms_bot")


class PrivateRoomsBot(commands.Bot):
    def __init__(self) -> None:
        intents = discord.Intents.default()
        super().__init__(
            command_prefix=commands.when_mentioned,
            intents=intents,
            help_command=None,
        )
        self.db = Database(DB_PATH)
        self.emoji_store = EmojiStore()
        self._initialized = False

    async def setup_hook(self) -> None:
        await self.db.connect()
        await self.emoji_store.sync(self, self.db)
        await self.add_cog(PrivateRoomsCog(self, self.db, self.emoji_store))
        self.add_view(ControlPanelView(self.db, self.emoji_store))
        await self.tree.sync()

    async def on_ready(self) -> None:
        if not self._initialized:
            self._initialized = True
            cog = self.get_cog("PrivateRoomsCog")
            if isinstance(cog, PrivateRoomsCog):
                await cog.cleanup_stale_rooms()
                await cog.refresh_panels()
        log.info("Бот запущен как %s (ID: %s)", self.user, self.user.id if self.user else "?")

    async def close(self) -> None:
        await self.db.close()
        await super().close()


def main() -> None:
    load_dotenv()
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token or token == "your_discord_bot_token_here":
        raise SystemExit("Укажи BOT_TOKEN в файле .env")

    bot = PrivateRoomsBot()
    bot.run(token)


if __name__ == "__main__":
    main()
