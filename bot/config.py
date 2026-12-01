from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
EMOJI_DIR = BASE_DIR / "assets" / "emojis"
DB_PATH = BASE_DIR / "database.db"

EMBED_COLOR = 0x00CEC9  # Бирюзовая полоска embed в тон эмодзи

EMOJI_KEYS = (
    "limit",
    "lock",
    "unlock",
    "deny",
    "allow",
    "rename",
    "transfer",
    "kick",
    "mute",
    "unmute",
)

EMOJI_PREFIX = "pr_"

POPULAR_GAMES = (
    "Counter-Strike 2",
    "Dota 2",
    "Valorant",
    "Minecraft",
    "GTA V",
    "Fortnite",
    "League of Legends",
    "PUBG",
    "Apex Legends",
    "Roblox",
)
