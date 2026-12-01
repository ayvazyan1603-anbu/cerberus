import logging
import discord
from discord import app_commands
from discord.ext import commands

from ..database import Database, GuildConfig
from ..emojis import EmojiStore
from ..views import ControlPanelView, build_control_embed

log = logging.getLogger(__name__)


class PrivateRoomsCog(commands.Cog):
    """Управление приватными голосовыми комнатами."""

    def __init__(self, bot: commands.Bot, db: Database, emojis: EmojiStore) -> None:
        self.bot = bot
        self.db = db
        self.emojis = emojis

    @app_commands.command(
        name="setup",
        description="Создать категорию, панель управления и голосовой канал для приватных комнат",
    )
    @app_commands.guild_only()
    @app_commands.default_permissions(administrator=True)
    async def setup_cmd(self, interaction: discord.Interaction) -> None:
        guild = interaction.guild
        member = interaction.user
        if guild is None or not isinstance(member, discord.Member):
            await interaction.response.send_message(
                "Команда доступна только на сервере.", ephemeral=True
            )
            return

        if not member.guild_permissions.administrator:
            await interaction.response.send_message(
                "Эту команду могут использовать только администраторы.", ephemeral=True
            )
            return

        me = guild.me
        perms = me.guild_permissions
        missing = [
            label
            for ok, label in (
                (perms.manage_channels, "Управление каналами"),
                (perms.manage_roles, "Управление ролями/правами"),
                (perms.move_members, "Перемещать участников"),
                (perms.mute_members, "Отключать микрофон участникам"),
                (perms.send_messages, "Отправлять сообщения"),
                (perms.embed_links, "Встраивать ссылки"),
            )
            if not ok
        ]
        if missing:
            await interaction.response.send_message(
                f"Боту не хватает прав: {', '.join(missing)}.", ephemeral=True
            )
            return

        await interaction.response.defer(ephemeral=True)

        category = await guild.create_category(
            name="Приватные комнаты",
            reason=f"Настройка приватных комнат ({member})",
        )

        panel_overwrites = {
            guild.default_role: discord.PermissionOverwrite(
                view_channel=True,
                send_messages=False,
                add_reactions=False,
                create_public_threads=False,
                create_private_threads=False,
                send_messages_in_threads=False,
            ),
            me: discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                embed_links=True,
                manage_messages=True,
                read_message_history=True,
            ),
        }

        panel_channel = await guild.create_text_channel(
            name="управление-комнатой",
            category=category,
            overwrites=panel_overwrites,
            reason="Канал управления приватными комнатами",
        )

        creator_channel = await guild.create_voice_channel(
            name="Создать комнату",
            category=category,
            reason="Канал создания приватных комнат",
        )

        embed = build_control_embed(self.emojis)
        view = ControlPanelView(self.db, self.emojis)
        panel_msg = await panel_channel.send(embed=embed, view=view)

        await self.db.upsert_guild_config(
            GuildConfig(
                guild_id=guild.id,
                category_id=category.id,
                panel_channel_id=panel_channel.id,
                panel_message_id=panel_msg.id,
                creator_channel_id=creator_channel.id,
            )
        )

        await interaction.followup.send(
            f"Готово.\nПанель: {panel_channel.mention}\nГолосовой канал: {creator_channel.mention}",
            ephemeral=True,
        )

    @commands.Cog.listener()
    async def on_voice_state_update(
        self,
        member: discord.Member,
        before: discord.VoiceState,
        after: discord.VoiceState,
    ) -> None:
        if member.bot:
            return

        guild = member.guild

        # 1. Синхронизация мута при выходе/переходе между каналами
        if before.channel != after.channel:
            if before.channel is not None and await self.db.is_room_muted(before.channel.id, member.id):
                if after.channel is None:
                    await self.db.add_pending_unmute(guild.id, member.id)
                elif not await self.db.is_room_muted(after.channel.id, member.id):
                    if member.voice and member.voice.mute:
                        try:
                            await member.edit(mute=False, reason="Выход из комнаты с мутом")
                        except discord.HTTPException:
                            pass

            if after.channel is not None:
                if await self.db.is_room_muted(after.channel.id, member.id):
                    if member.voice and not member.voice.mute:
                        try:
                            await member.edit(mute=True, reason="Мут в приватной комнате")
                        except discord.HTTPException:
                            pass
                elif await self.db.pop_pending_unmute(guild.id, member.id):
                    if member.voice and member.voice.mute:
                        try:
                            await member.edit(mute=False, reason="Снятие мута после выхода из приватной комнаты")
                        except discord.HTTPException:
                            pass

        # 2. Удаление пустой приватной комнаты
        if before.channel is not None and before.channel != after.channel:
            if await self.db.get_room_owner(before.channel.id) is not None:
                if len(before.channel.members) == 0:
                    await self.db.delete_room(before.channel.id)
                    try:
                        await before.channel.delete(reason="Приватная комната пуста")
                    except discord.HTTPException:
                        pass

        # 3. Создание новой приватной комнаты при входе в канал-создатель
        if after.channel is not None and after.channel != before.channel:
            cfg = await self.db.get_guild_config(guild.id)
            if cfg is None or after.channel.id != cfg.creator_channel_id:
                return

            category = after.channel.category
            if category is None:
                maybe_cat = guild.get_channel(cfg.category_id)
                if isinstance(maybe_cat, discord.CategoryChannel):
                    category = maybe_cat

            overwrites = dict(category.overwrites) if category is not None else {}
            overwrites[member] = discord.PermissionOverwrite(
                view_channel=True,
                connect=True,
                speak=True,
            )
            overwrites[guild.me] = discord.PermissionOverwrite(
                view_channel=True,
                connect=True,
                manage_channels=True,
                manage_permissions=True,
                move_members=True,
                mute_members=True,
            )

            try:
                room = await guild.create_voice_channel(
                    name=f"Комната {member.display_name}"[:100],
                    category=category,
                    overwrites=overwrites,
                    reason=f"Приватная комната для {member}",
                )
            except discord.HTTPException as exc:
                log.warning("Не удалось создать приватный канал в %s: %s", guild.id, exc)
                return

            await self.db.create_room(room.id, guild.id, member.id)
            try:
                await member.move_to(room, reason="Перемещение в личную приватную комнату")
            except discord.HTTPException:
                await self.db.delete_room(room.id)
                try:
                    await room.delete(reason="Не удалось переместить создателя")
                except discord.HTTPException:
                    pass

    @commands.Cog.listener()
    async def on_guild_channel_delete(self, channel: discord.abc.GuildChannel) -> None:
        if isinstance(channel, discord.VoiceChannel):
            await self.db.delete_room(channel.id)

    async def cleanup_stale_rooms(self) -> None:
        for channel_id, guild_id, _ in await self.db.list_rooms():
            guild = self.bot.get_guild(guild_id)
            if guild is None:
                await self.db.delete_room(channel_id)
                continue
            channel = guild.get_channel(channel_id)
            if not isinstance(channel, discord.VoiceChannel):
                await self.db.delete_room(channel_id)
                continue
            if len(channel.members) == 0:
                await self.db.delete_room(channel_id)
                try:
                    await channel.delete(reason="Очистка пустой приватной комнаты при запуске")
                except discord.HTTPException:
                    pass

    async def refresh_panels(self) -> None:
        """Обновляет существующие сообщения панелей (цвет embed и эмодзи)."""
        embed = build_control_embed(self.emojis)
        view = ControlPanelView(self.db, self.emojis)
        for cfg in await self.db.list_guild_configs():
            guild = self.bot.get_guild(cfg.guild_id)
            if guild is None:
                continue
            channel = guild.get_channel(cfg.panel_channel_id)
            if not isinstance(channel, discord.TextChannel):
                continue
            try:
                msg = await channel.fetch_message(cfg.panel_message_id)
                await msg.edit(embed=embed, view=view)
            except discord.HTTPException:
                pass
