"""Processed videos and daily usage, in one JSON file."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

MAX_ATTEMPTS = 3
FIRST_RUN_LOOKBACK = timedelta(hours=48)
MAX_LOOKBACK = timedelta(days=14)
QUOTA_TIMEZONE = ZoneInfo("America/Los_Angeles")  # Gemini daily quotas reset at Pacific midnight


class State:
    def __init__(self, path: Path, now=lambda: datetime.now(UTC)):
        self.path = path
        self._now = now
        self.data = json.loads(path.read_text()) if path.exists() else {}
        self.data.setdefault("videos", {})
        self.data.setdefault("usage", {})

    def discovery_start(self) -> datetime:
        """The first channel listing sets the starting point. Single-video runs do not."""
        self.data.setdefault("since", (self._now() - FIRST_RUN_LOOKBACK).isoformat())
        return max(datetime.fromisoformat(self.data["since"]), self._now() - MAX_LOOKBACK)

    def is_settled(self, video_id: str) -> bool:
        """True if automatic runs must not try this video again."""
        entry = self.data["videos"].get(video_id, {})
        return entry.get("status") == "published" or entry.get("attempts", 0) >= MAX_ATTEMPTS

    def usage_today(self) -> tuple[int, int]:
        """(videos, seconds of video) sent to the model today."""
        today = self.data["usage"].get(self._today(), {})
        return today.get("videos", 0), today.get("seconds", 0)

    def add_usage(self, seconds: int) -> None:
        videos, total = self.usage_today()
        # Only today matters, so older days are dropped.
        self.data["usage"] = {self._today(): {"videos": videos + 1, "seconds": total + seconds}}

    def record_published(self, video_id: str, title: str, urls: dict[str, str], model: str | None) -> None:
        entry = self._entry(video_id, title)
        entry.update(status="published", publishers=urls)
        entry.pop("error", None)
        if model:
            entry["model"] = model

    def record_failure(self, video_id: str, title: str, error: str) -> None:
        entry = self._entry(video_id, title)
        entry.update(status="failed", attempts=entry.get("attempts", 0) + 1, error=error[:300])

    def save(self) -> None:
        self.data["last_run_at"] = self._now().isoformat()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self.data, indent=2, sort_keys=True) + "\n")
        temporary.replace(self.path)  # atomic: a crash never leaves half a file

    def _today(self) -> str:
        return self._now().astimezone(QUOTA_TIMEZONE).date().isoformat()

    def _entry(self, video_id: str, title: str) -> dict:
        entry = self.data["videos"].setdefault(video_id, {})
        entry.update(title=title, updated_at=self._now().isoformat())
        return entry
