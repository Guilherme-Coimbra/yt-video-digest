"""Settings from the environment (and .env for local runs) and channels.toml."""

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Channel:
    name: str
    channel_id: str


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str
    youtube_api_key: str
    notion_token: str
    notion_parent_page_id: str
    models: tuple[str, ...]  # in order of preference
    daily_limit: int
    daily_max_seconds: int
    state_path: Path


def load_dotenv(path: Path = Path(".env")) -> None:
    """Read KEY=value lines. Variables that are already set take priority."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def load_settings() -> Settings:
    load_dotenv()

    def required(name: str) -> str:
        value = os.environ.get(name, "")
        if not value:
            raise SystemExit(f"Missing setting: {name}. See .env.example.")
        return value

    def optional(name: str, default: str) -> str:
        # GitHub Actions passes unset variables as empty strings.
        return os.environ.get(name) or default

    models = (
        optional("GEMINI_MODEL", "gemini-3.6-flash"),
        optional("GEMINI_FALLBACK_MODEL", "gemini-3.5-flash-lite"),
    )
    return Settings(
        gemini_api_key=required("GEMINI_API_KEY"),
        youtube_api_key=required("YOUTUBE_API_KEY"),
        notion_token=required("NOTION_TOKEN"),
        notion_parent_page_id=required("NOTION_PARENT_PAGE_ID"),
        models=tuple(dict.fromkeys(models)),
        daily_limit=int(optional("DAILY_LIMIT", "10")),
        daily_max_seconds=8 * 3600,  # free-tier cap on YouTube input per day
        state_path=Path(optional("STATE_PATH", "state.json")),
    )


def load_channels(path: Path = Path("channels.toml")) -> list[Channel]:
    return [Channel(**c) for c in tomllib.loads(path.read_text())["channels"]]
