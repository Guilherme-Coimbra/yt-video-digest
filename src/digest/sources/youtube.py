"""YouTube Data API v3: video details and new uploads of a channel."""

import re
from datetime import datetime
from urllib.parse import parse_qs, urlparse

import httpx

from digest.models import Video

API = "https://www.googleapis.com/youtube/v3/"
VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}")


def video_id_from_url(url: str) -> str | None:
    parsed = urlparse(url.strip())
    host = (parsed.hostname or "").removeprefix("www.").removeprefix("m.")
    path = parsed.path.strip("/").split("/")
    candidate = None
    if host == "youtu.be":
        candidate = path[0]
    elif host == "youtube.com":
        if path[0] == "watch":
            candidate = parse_qs(parsed.query).get("v", [None])[0]
        elif path[0] in ("shorts", "live", "embed") and len(path) > 1:
            candidate = path[1]
    return candidate if candidate and VIDEO_ID.fullmatch(candidate) else None


def parse_duration(value: str) -> int:
    """ISO 8601 duration such as PT1H2M3S, in seconds."""
    match = re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", value)
    if not match:
        return 0
    days, hours, minutes, seconds = (int(x or 0) for x in match.groups())
    return days * 86400 + hours * 3600 + minutes * 60 + seconds


class YouTubeClient:
    def __init__(self, api_key: str, http: httpx.Client | None = None):
        # The key goes in a header so that it never appears in URLs or error messages.
        self._http = http or httpx.Client(timeout=30, transport=httpx.HTTPTransport(retries=3))
        self._headers = {"X-goog-api-key": api_key}

    def _get(self, path: str, **params) -> dict:
        response = self._http.get(API + path, params=params, headers=self._headers)
        response.raise_for_status()
        return response.json()

    def videos(self, ids: list[str]) -> list[Video]:
        """Details for public videos. Private or deleted IDs are left out."""
        found = []
        for start in range(0, len(ids), 50):
            data = self._get("videos", part="snippet,contentDetails", id=",".join(ids[start : start + 50]))
            for item in data["items"]:
                snippet = item["snippet"]
                found.append(
                    Video(
                        id=item["id"],
                        title=snippet["title"],
                        channel=snippet["channelTitle"],
                        published_at=snippet["publishedAt"],
                        duration_s=parse_duration(item["contentDetails"].get("duration", "")),
                        live=snippet.get("liveBroadcastContent", "none") != "none",
                    )
                )
        return found

    def upload_ids(self, channel_id: str, since: datetime) -> list[str]:
        playlist = "UU" + channel_id.removeprefix("UC")  # the channel's uploads playlist
        ids, token = [], ""
        while True:
            data = self._get(
                "playlistItems",
                part="contentDetails",
                playlistId=playlist,
                maxResults=50,
                pageToken=token,
            )
            recent = [
                item["contentDetails"]["videoId"]
                for item in data["items"]
                if "videoPublishedAt" in item["contentDetails"]
                and datetime.fromisoformat(item["contentDetails"]["videoPublishedAt"]) >= since
            ]
            ids += recent
            token = data.get("nextPageToken", "")
            # The list is only roughly ordered, so stop when a whole page is old.
            if not token or not recent:
                return ids


class YouTubeChannelSource:
    def __init__(self, client: YouTubeClient, channel_id: str):
        self._client = client
        self._channel_id = channel_id

    def discover(self, since: datetime) -> list[Video]:
        return self._client.videos(self._client.upload_ids(self._channel_id, since))
