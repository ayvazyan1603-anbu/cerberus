from dataclasses import dataclass
from pathlib import Path
import aiosqlite


@dataclass(frozen=True)
class GuildConfig:
    guild_id: int
    category_id: int
    panel_channel_id: int
    panel_message_id: int
    creator_channel_id: int


class Database:
    """Асинхронная обёртка над SQLite для хранения настроек и приватных комнат."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._conn: aiosqlite.Connection | None = None

    async def connect(self) -> None:
        self._conn = await aiosqlite.connect(self.path)
        await self._conn.execute("PRAGMA journal_mode=WAL;")
        await self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS guild_configs (
                guild_id INTEGER PRIMARY KEY,
                category_id INTEGER NOT NULL,
                panel_channel_id INTEGER NOT NULL,
                panel_message_id INTEGER NOT NULL,
                creator_channel_id INTEGER NOT NULL
            )
            """
        )
        await self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS private_rooms (
                channel_id INTEGER PRIMARY KEY,
                guild_id INTEGER NOT NULL,
                owner_id INTEGER NOT NULL
            )
            """
        )
        await self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS room_mutes (
                channel_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                PRIMARY KEY (channel_id, user_id)
            )
            """
        )
        await self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS pending_unmutes (
                guild_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                PRIMARY KEY (guild_id, user_id)
            )
            """
        )
        await self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS emoji_hashes (
                name TEXT PRIMARY KEY,
                sha256 TEXT NOT NULL
            )
            """
        )
        await self._conn.commit()

    async def close(self) -> None:
        if self._conn is not None:
            await self._conn.close()
            self._conn = None

    @property
    def conn(self) -> aiosqlite.Connection:
        if self._conn is None:
            raise RuntimeError("Database is not connected")
        return self._conn

    async def upsert_guild_config(self, cfg: GuildConfig) -> None:
        await self.conn.execute(
            """
            INSERT INTO guild_configs (
                guild_id, category_id, panel_channel_id, panel_message_id, creator_channel_id
            ) VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(guild_id) DO UPDATE SET
                category_id = excluded.category_id,
                panel_channel_id = excluded.panel_channel_id,
                panel_message_id = excluded.panel_message_id,
                creator_channel_id = excluded.creator_channel_id
            """,
            (
                cfg.guild_id,
                cfg.category_id,
                cfg.panel_channel_id,
                cfg.panel_message_id,
                cfg.creator_channel_id,
            ),
        )
        await self.conn.commit()

    async def get_guild_config(self, guild_id: int) -> GuildConfig | None:
        async with self.conn.execute(
            """
            SELECT guild_id, category_id, panel_channel_id, panel_message_id, creator_channel_id
            FROM guild_configs WHERE guild_id = ?
            """,
            (guild_id,),
        ) as cursor:
            row = await cursor.fetchone()
        return GuildConfig(*row) if row else None

    async def create_room(self, channel_id: int, guild_id: int, owner_id: int) -> None:
        await self.conn.execute(
            "INSERT OR REPLACE INTO private_rooms (channel_id, guild_id, owner_id) VALUES (?, ?, ?)",
            (channel_id, guild_id, owner_id),
        )
        await self.conn.commit()

    async def get_room_owner(self, channel_id: int) -> int | None:
        async with self.conn.execute(
            "SELECT owner_id FROM private_rooms WHERE channel_id = ?",
            (channel_id,),
        ) as cursor:
            row = await cursor.fetchone()
        return int(row[0]) if row else None

    async def get_room_by_owner(self, guild_id: int, owner_id: int) -> int | None:
        async with self.conn.execute(
            "SELECT channel_id FROM private_rooms WHERE guild_id = ? AND owner_id = ? ORDER BY rowid DESC LIMIT 1",
            (guild_id, owner_id),
        ) as cursor:
            row = await cursor.fetchone()
        return int(row[0]) if row else None

    async def set_room_owner(self, channel_id: int, owner_id: int) -> None:
        await self.conn.execute(
            "UPDATE private_rooms SET owner_id = ? WHERE channel_id = ?",
            (owner_id, channel_id),
        )
        await self.conn.commit()

    async def delete_room(self, channel_id: int) -> None:
        await self.conn.execute("DELETE FROM private_rooms WHERE channel_id = ?", (channel_id,))
        await self.conn.execute("DELETE FROM room_mutes WHERE channel_id = ?", (channel_id,))
        await self.conn.commit()

    async def list_rooms(self) -> list[tuple[int, int, int]]:
        async with self.conn.execute(
            "SELECT channel_id, guild_id, owner_id FROM private_rooms"
        ) as cursor:
            rows = await cursor.fetchall()
        return [(int(c), int(g), int(o)) for c, g, o in rows]

    async def add_room_mute(self, channel_id: int, user_id: int) -> None:
        await self.conn.execute(
            "INSERT OR IGNORE INTO room_mutes (channel_id, user_id) VALUES (?, ?)",
            (channel_id, user_id),
        )
        await self.conn.commit()

    async def remove_room_mute(self, channel_id: int, user_id: int) -> bool:
        cursor = await self.conn.execute(
            "DELETE FROM room_mutes WHERE channel_id = ? AND user_id = ?",
            (channel_id, user_id),
        )
        await self.conn.commit()
        return cursor.rowcount > 0

    async def is_room_muted(self, channel_id: int, user_id: int) -> bool:
        async with self.conn.execute(
            "SELECT 1 FROM room_mutes WHERE channel_id = ? AND user_id = ?",
            (channel_id, user_id),
        ) as cursor:
            return await cursor.fetchone() is not None

    async def add_pending_unmute(self, guild_id: int, user_id: int) -> None:
        await self.conn.execute(
            "INSERT OR IGNORE INTO pending_unmutes (guild_id, user_id) VALUES (?, ?)",
            (guild_id, user_id),
        )
        await self.conn.commit()

    async def pop_pending_unmute(self, guild_id: int, user_id: int) -> bool:
        cursor = await self.conn.execute(
            "DELETE FROM pending_unmutes WHERE guild_id = ? AND user_id = ?",
            (guild_id, user_id),
        )
        await self.conn.commit()
        return cursor.rowcount > 0

    async def list_guild_configs(self) -> list[GuildConfig]:
        async with self.conn.execute(
            """
            SELECT guild_id, category_id, panel_channel_id, panel_message_id, creator_channel_id
            FROM guild_configs
            """
        ) as cursor:
            rows = await cursor.fetchall()
        return [GuildConfig(*row) for row in rows]

    async def get_emoji_hash(self, name: str) -> str | None:
        async with self.conn.execute(
            "SELECT sha256 FROM emoji_hashes WHERE name = ?",
            (name,),
        ) as cursor:
            row = await cursor.fetchone()
        return str(row[0]) if row else None

    async def set_emoji_hash(self, name: str, sha256: str) -> None:
        await self.conn.execute(
            """
            INSERT INTO emoji_hashes (name, sha256) VALUES (?, ?)
            ON CONFLICT(name) DO UPDATE SET sha256 = excluded.sha256
            """,
            (name, sha256),
        )
        await self.conn.commit()
