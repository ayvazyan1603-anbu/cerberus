import logging
import discord
from .config import EMOJI_DIR, EMOJI_KEYS, EMOJI_PREFIX

log = logging.getLogger(__name__)

FALLBACK_EMOJIS: dict[str, str] = {
    "limit": "👥",
    "lock": "🔒",
    "unlock": "🔓",
    "deny": "➖",
    "allow": "➕",
    "rename": "✏️",
    "transfer": "🔄",
    "kick": "🚪",
    "mute": "🎙️",
    "unmute": "🔇",
}


class EmojiStore:
    """Управляет кастомными зелёно-белыми Application Emojis бота."""

    def __init__(self) -> None:
        self._emojis: dict[str, discord.Emoji | discord.PartialEmoji] = {}

    async def sync(self, client: discord.Client) -> None:
        """Загружает недостающие эмодзи в приложение Discord и кэширует их ID."""
        existing_by_name: dict[str, discord.Emoji] = {}
        try:
            app_emojis = await client.fetch_application_emojis()
            existing_by_name = {e.name: e for e in app_emojis}
        except discord.HTTPException as exc:
            log.warning("Не удалось получить Application Emojis: %s", exc)

        for key in EMOJI_KEYS:
            name = f"{EMOJI_PREFIX}{key}"
            emoji = existing_by_name.get(name)
            if emoji is None:
                png_path = EMOJI_DIR / f"{key}.png"
                if not png_path.exists():
                    log.warning("Файл эмодзи не найден: %s", png_path)
                    continue
                try:
                    emoji = await client.create_application_emoji(
                        name=name,
                        image=png_path.read_bytes(),
                    )
                    log.info("Создан Application Emoji: %s (%s)", name, emoji.id)
                except discord.HTTPException as exc:
                    log.warning("Не удалось создать эмодзи %s: %s", name, exc)
                    continue

            self._emojis[key] = discord.PartialEmoji(name=emoji.name, id=emoji.id)

    def button_emoji(self, key: str) -> discord.PartialEmoji | str:
        return self._emojis.get(key, FALLBACK_EMOJIS[key])

    def text_emoji(self, key: str) -> str:
        emoji = self._emojis.get(key)
        return str(emoji) if emoji is not None else FALLBACK_EMOJIS[key]
