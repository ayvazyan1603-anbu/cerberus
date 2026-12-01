import hashlib
import logging
import discord
from .config import EMOJI_DIR, EMOJI_KEYS, EMOJI_PREFIX
from .database import Database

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
    """Управляет кастомными бирюзово-белыми Application Emojis бота."""

    def __init__(self) -> None:
        self._emojis: dict[str, discord.Emoji | discord.PartialEmoji] = {}

    async def sync(self, client: discord.Client, db: Database | None = None) -> None:
        """Загружает или обновляет эмодзи в приложении Discord и кэширует их ID."""
        existing_by_name: dict[str, discord.Emoji] = {}
        try:
            app_emojis = await client.fetch_application_emojis()
            existing_by_name = {e.name: e for e in app_emojis}
        except discord.HTTPException as exc:
            log.warning("Не удалось получить Application Emojis: %s", exc)

        for key in EMOJI_KEYS:
            name = f"{EMOJI_PREFIX}{key}"
            png_path = EMOJI_DIR / f"{key}.png"
            if not png_path.exists():
                log.warning("Файл эмодзи не найден: %s", png_path)
                continue

            image_bytes = png_path.read_bytes()
            image_hash = hashlib.sha256(image_bytes).hexdigest()
            stored_hash = await db.get_emoji_hash(name) if db is not None else None

            emoji = existing_by_name.get(name)
            needs_upload = emoji is None or (db is not None and stored_hash != image_hash)

            if needs_upload:
                if emoji is not None:
                    try:
                        await emoji.delete()
                        log.info("Удалён устаревший Application Emoji: %s (%s)", name, emoji.id)
                    except discord.HTTPException as exc:
                        log.warning("Не удалось удалить эмодзи %s: %s", name, exc)
                try:
                    emoji = await client.create_application_emoji(
                        name=name,
                        image=image_bytes,
                    )
                    log.info("Создан Application Emoji: %s (%s)", name, emoji.id)
                    if db is not None:
                        await db.set_emoji_hash(name, image_hash)
                except discord.HTTPException as exc:
                    log.warning("Не удалось создать эмодзи %s: %s", name, exc)
                    continue
            elif db is not None and stored_hash is None:
                await db.set_emoji_hash(name, image_hash)

            self._emojis[key] = discord.PartialEmoji(name=emoji.name, id=emoji.id)

    def button_emoji(self, key: str) -> discord.PartialEmoji | str:
        return self._emojis.get(key, FALLBACK_EMOJIS[key])

    def text_emoji(self, key: str) -> str:
        emoji = self._emojis.get(key)
        return str(emoji) if emoji is not None else FALLBACK_EMOJIS[key]
