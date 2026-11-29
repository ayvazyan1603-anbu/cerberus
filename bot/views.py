import discord
from .config import EMBED_COLOR, POPULAR_GAMES
from .database import Database
from .emojis import EmojiStore


def build_control_embed(emojis: EmojiStore) -> discord.Embed:
    """Собирает embed панели управления приватными комнатами."""
    description = (
        "> Жми следующие кнопки, чтобы\n"
        "> настроить свою комнату\n\n"
        f"{emojis.text_emoji('limit')} — Установить лимит\n"
        f"{emojis.text_emoji('lock')} — Закрыть комнату\n"
        f"{emojis.text_emoji('unlock')} — Открыть комнату\n"
        f"{emojis.text_emoji('deny')} — Забрать доступ\n"
        f"{emojis.text_emoji('allow')} — Выдать доступ\n\n"
        f"{emojis.text_emoji('rename')} — Сменить название\n"
        f"{emojis.text_emoji('transfer')} — Передать владельца\n"
        f"{emojis.text_emoji('kick')} — Выгнать из комнаты\n"
        f"{emojis.text_emoji('mute')} — Забрать право говорить\n"
        f"{emojis.text_emoji('unmute')} — Вернуть право говорить\n\n"
        "Использовать их можно только когда у тебя\n"
        "есть приватный канал"
    )
    return discord.Embed(
        title="Управление приватной комнатой",
        description=description,
        color=EMBED_COLOR,
    )


async def send_ephemeral(interaction: discord.Interaction, text: str) -> None:
    if interaction.response.is_done():
        await interaction.followup.send(text, ephemeral=True)
    else:
        await interaction.response.send_message(text, ephemeral=True)


async def resolve_owned_room(
    interaction: discord.Interaction,
    db: Database,
) -> discord.VoiceChannel | None:
    """Возвращает приватный голосовой канал, если пользователь является его владельцем."""
    guild = interaction.guild
    member = interaction.user
    if guild is None or not isinstance(member, discord.Member):
        await send_ephemeral(interaction, "Команда доступна только на сервере.")
        return None

    if member.voice and isinstance(member.voice.channel, discord.VoiceChannel):
        current_channel = member.voice.channel
        owner_id = await db.get_room_owner(current_channel.id)
        if owner_id is not None:
            if owner_id == member.id:
                return current_channel
            await send_ephemeral(interaction, "Управлять комнатой может только её владелец.")
            return None

    owned_channel_id = await db.get_room_by_owner(guild.id, member.id)
    if owned_channel_id is not None:
        channel = guild.get_channel(owned_channel_id)
        if isinstance(channel, discord.VoiceChannel):
            return channel
        await db.delete_room(owned_channel_id)

    await send_ephemeral(interaction, "У тебя нет приватного канала.")
    return None


async def rename_voice_channel(
    interaction: discord.Interaction,
    channel: discord.VoiceChannel,
    new_name: str,
) -> bool:
    try:
        await channel.edit(name=new_name[:100])
        return True
    except discord.HTTPException as exc:
        if exc.status == 429:
            await send_ephemeral(interaction, "Слишком частая смена названия. Попробуй через пару минут.")
        else:
            await send_ephemeral(interaction, "Не удалось изменить название комнаты.")
        return False


class LimitModal(discord.ui.Modal, title="Установить лимит"):
    limit_input = discord.ui.TextInput(
        label="Лимит пользователей (0–99)",
        placeholder="0 — без лимита",
        min_length=1,
        max_length=2,
        required=True,
    )

    def __init__(self, db: Database) -> None:
        super().__init__()
        self.db = db

    async def on_submit(self, interaction: discord.Interaction) -> None:
        channel = await resolve_owned_room(interaction, self.db)
        if channel is None:
            return

        raw = self.limit_input.value.strip()
        if not raw.isdigit():
            await send_ephemeral(interaction, "Укажи число от 0 до 99.")
            return

        limit = int(raw)
        if not 0 <= limit <= 99:
            await send_ephemeral(interaction, "Лимит должен быть от 0 до 99.")
            return

        try:
            await channel.edit(user_limit=limit)
        except discord.HTTPException:
            await send_ephemeral(interaction, "Не удалось установить лимит.")
            return

        text = "Лимит пользователей снят." if limit == 0 else f"Установлен лимит: **{limit}**."
        await send_ephemeral(interaction, text)


class RenameModal(discord.ui.Modal, title="Сменить название"):
    name_input = discord.ui.TextInput(
        label="Новое название комнаты",
        placeholder="Например: Потные катки",
        min_length=1,
        max_length=100,
        required=True,
    )

    def __init__(self, db: Database) -> None:
        super().__init__()
        self.db = db

    async def on_submit(self, interaction: discord.Interaction) -> None:
        channel = await resolve_owned_room(interaction, self.db)
        if channel is None:
            return

        new_name = self.name_input.value.strip()
        if not new_name:
            await send_ephemeral(interaction, "Название не может быть пустым.")
            return

        if await rename_voice_channel(interaction, channel, new_name):
            await send_ephemeral(interaction, f"Название изменено на **{new_name}**.")


async def finish_select(interaction: discord.Interaction, text: str) -> None:
    if interaction.response.is_done():
        await interaction.followup.send(text, ephemeral=True)
    else:
        await interaction.response.edit_message(content=text, view=None)


class UserActionView(discord.ui.View):
    """Временный селектор пользователя для действий над участниками комнаты."""

    def __init__(self, db: Database, action: str, placeholder: str) -> None:
        super().__init__(timeout=60)
        self.db = db
        self.action = action
        select = discord.ui.UserSelect(
            placeholder=placeholder,
            min_values=1,
            max_values=1,
        )
        select.callback = self._on_select
        self.add_item(select)

    async def _on_select(self, interaction: discord.Interaction) -> None:
        channel = await resolve_owned_room(interaction, self.db)
        if channel is None:
            return

        selected = interaction.data.get("values", [])
        if not selected or interaction.guild is None:
            await finish_select(interaction, "Пользователь не выбран.")
            return

        target_id = int(selected[0])
        target = interaction.guild.get_member(target_id)
        if target is None:
            await finish_select(interaction, "Пользователь не найден на сервере.")
            return

        owner_id = interaction.user.id
        try:
            if self.action == "deny":
                if target.id == owner_id:
                    await finish_select(interaction, "Нельзя забрать доступ у самого себя.")
                    return
                await channel.set_permissions(target, connect=False, view_channel=False)
                if target.voice and target.voice.channel == channel:
                    await target.move_to(None, reason="Доступ к приватной комнате отозван")
                await finish_select(interaction, f"Доступ для {target.mention} забран.")
                return

            if self.action == "allow":
                await channel.set_permissions(target, connect=True, view_channel=True)
                await finish_select(interaction, f"Доступ для {target.mention} выдан.")
                return

            if self.action == "transfer":
                if target.bot:
                    await finish_select(interaction, "Нельзя передать права боту.")
                    return
                if target.id == owner_id:
                    await finish_select(interaction, "Ты уже владелец этой комнаты.")
                    return
                if not (target.voice and target.voice.channel == channel):
                    await finish_select(interaction, "Пользователь должен находиться в этой комнате.")
                    return
                await self.db.set_room_owner(channel.id, target.id)
                await channel.set_permissions(target, connect=True, view_channel=True, speak=True)
                await finish_select(interaction, f"Права владельца переданы {target.mention}.")
                return

            if self.action == "kick":
                if target.id == owner_id:
                    await finish_select(interaction, "Нельзя выгнать самого себя.")
                    return
                if not (target.voice and target.voice.channel == channel):
                    await finish_select(interaction, "Пользователь не находится в твоей комнате.")
                    return
                await target.move_to(None, reason="Кикнут владельцем приватной комнаты")
                await finish_select(interaction, f"{target.mention} выгнан из комнаты.")
                return

            if self.action == "mute":
                if target.id == owner_id:
                    await finish_select(interaction, "Нельзя забрать право говорить у самого себя.")
                    return
                await channel.set_permissions(target, speak=False)
                await self.db.add_room_mute(channel.id, target.id)
                if target.voice and target.voice.channel == channel:
                    try:
                        await target.edit(mute=True, reason="Мут в приватной комнате")
                    except discord.HTTPException:
                        pass
                await finish_select(interaction, f"У {target.mention} забрано право говорить.")
                return

            if self.action == "unmute":
                await channel.set_permissions(target, speak=True)
                await self.db.remove_room_mute(channel.id, target.id)
                if target.voice and target.voice.channel == channel:
                    try:
                        await target.edit(mute=False, reason="Размут в приватной комнате")
                    except discord.HTTPException:
                        pass
                await finish_select(interaction, f"{target.mention} возвращено право говорить.")
        except discord.HTTPException:
            await finish_select(interaction, "Недостаточно прав или канал больше не существует.")


class GameSelect(discord.ui.Select):
    def __init__(self, db: Database) -> None:
        self.db = db
        options = [discord.SelectOption(label=game, value=game) for game in POPULAR_GAMES]
        super().__init__(
            custom_id="pr:game_select",
            placeholder="Выберите, в какую игру хотите сыграть...",
            min_values=1,
            max_values=1,
            options=options,
            row=0,
        )

    async def callback(self, interaction: discord.Interaction) -> None:
        channel = await resolve_owned_room(interaction, self.db)
        if channel is None:
            return

        game = self.values[0]
        if await rename_voice_channel(interaction, channel, game):
            await send_ephemeral(interaction, f"Название комнаты изменено на **{game}**.")


class ControlPanelView(discord.ui.View):
    """Постоянная панель управления приватной комнатой."""

    def __init__(self, db: Database, emojis: EmojiStore) -> None:
        super().__init__(timeout=None)
        self.db = db
        self.add_item(GameSelect(db))

        # Кнопки добавляются в точном порядке как на скриншоте
        row1 = [
            ("pr:limit", "limit", self._on_limit),
            ("pr:lock", "lock", self._on_lock),
            ("pr:unlock", "unlock", self._on_unlock),
            ("pr:deny", "deny", self._on_deny),
            ("pr:allow", "allow", self._on_allow),
        ]
        row2 = [
            ("pr:transfer", "transfer", self._on_transfer),
            ("pr:rename", "rename", self._on_rename),
            ("pr:kick", "kick", self._on_kick),
            ("pr:mute", "mute", self._on_mute),
            ("pr:unmute", "unmute", self._on_unmute),
        ]

        for row_idx, specs in ((1, row1), (2, row2)):
            for custom_id, emoji_key, cb in specs:
                btn = discord.ui.Button(
                    style=discord.ButtonStyle.secondary,
                    emoji=emojis.button_emoji(emoji_key),
                    custom_id=custom_id,
                    row=row_idx,
                )
                btn.callback = cb
                self.add_item(btn)

    async def _on_limit(self, interaction: discord.Interaction) -> None:
        channel = await resolve_owned_room(interaction, self.db)
        if channel is None:
            return
        await interaction.response.send_modal(LimitModal(self.db))

    async def _on_lock(self, interaction: discord.Interaction) -> None:
        channel = await resolve_owned_room(interaction, self.db)
        if channel is None or interaction.guild is None:
            return
        await channel.set_permissions(interaction.guild.default_role, connect=False)
        await channel.set_permissions(interaction.user, connect=True, view_channel=True)
        await send_ephemeral(interaction, "Комната закрыта.")

    async def _on_unlock(self, interaction: discord.Interaction) -> None:
        channel = await resolve_owned_room(interaction, self.db)
        if channel is None or interaction.guild is None:
            return
        await channel.set_permissions(interaction.guild.default_role, connect=True)
        await send_ephemeral(interaction, "Комната открыта.")

    async def _on_deny(self, interaction: discord.Interaction) -> None:
        if await resolve_owned_room(interaction, self.db) is None:
            return
        await interaction.response.send_message(
            view=UserActionView(self.db, "deny", "Выберите, у кого забрать доступ"),
            ephemeral=True,
        )

    async def _on_allow(self, interaction: discord.Interaction) -> None:
        if await resolve_owned_room(interaction, self.db) is None:
            return
        await interaction.response.send_message(
            view=UserActionView(self.db, "allow", "Выберите, кому выдать доступ"),
            ephemeral=True,
        )

    async def _on_transfer(self, interaction: discord.Interaction) -> None:
        if await resolve_owned_room(interaction, self.db) is None:
            return
        await interaction.response.send_message(
            view=UserActionView(self.db, "transfer", "Выберите нового владельца"),
            ephemeral=True,
        )

    async def _on_rename(self, interaction: discord.Interaction) -> None:
        if await resolve_owned_room(interaction, self.db) is None:
            return
        await interaction.response.send_modal(RenameModal(self.db))

    async def _on_kick(self, interaction: discord.Interaction) -> None:
        if await resolve_owned_room(interaction, self.db) is None:
            return
        await interaction.response.send_message(
            view=UserActionView(self.db, "kick", "Выберите, кого выгнать из комнаты"),
            ephemeral=True,
        )

    async def _on_mute(self, interaction: discord.Interaction) -> None:
        if await resolve_owned_room(interaction, self.db) is None:
            return
        await interaction.response.send_message(
            view=UserActionView(self.db, "mute", "Выберите, у кого забрать право говорить"),
            ephemeral=True,
        )

    async def _on_unmute(self, interaction: discord.Interaction) -> None:
        if await resolve_owned_room(interaction, self.db) is None:
            return
        await interaction.response.send_message(
            view=UserActionView(self.db, "unmute", "Выберите, кому вернуть право говорить"),
            ephemeral=True,
        )
