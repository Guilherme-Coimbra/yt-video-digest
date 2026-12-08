"""One database row per video, with the notes as the page body."""

from digest.models import Digest
from digest.notion import NotionDatabase
from digest.render import DISCLAIMER, moment_url, sections
from digest.sources.youtube import video_id_from_url

TEXT_LIMIT = 2000  # Notion limit for one rich-text object
BLOCKS_PER_REQUEST = 100


def rich(text: str, url: str | None = None) -> list[dict]:
    link = {"link": {"url": url}} if url else {}
    return [
        {"type": "text", "text": {"content": text[i : i + TEXT_LIMIT], **link}}
        for i in range(0, len(text), TEXT_LIMIT)
    ]


def block(kind: str, content: list[dict], **extra) -> dict:
    return {"object": "block", "type": kind, kind: {"rich_text": content, **extra}}


def page_blocks(digest: Digest) -> list[dict]:
    blocks = [
        block("callout", rich(DISCLAIMER), icon={"type": "emoji", "emoji": "🤖"}),
        block("paragraph", rich("Watch on YouTube", digest.video.url)),
    ]
    for heading, kind, items in sections(digest):
        blocks.append(block("heading_2", rich(heading)))
        if kind == "text":
            blocks += [block("paragraph", rich(item)) for item in items]
        elif kind == "bullets":
            blocks += [block("bulleted_list_item", rich(item)) for item in items]
        else:
            blocks += [
                block(
                    "bulleted_list_item",
                    rich(m.timestamp, moment_url(digest, m)) + rich(f" {m.label}"),
                )
                for m in items
            ]
    return blocks


def properties(digest: Digest) -> dict:
    video, notes = digest.video, digest.notes
    topics = dict.fromkeys(t.replace(",", " ").strip()[:100] for t in notes.topics)
    return {
        "Name": {"title": rich(video.title)},
        "Video ID": {"rich_text": rich(video.id)},
        "URL": {"url": video.url},
        "Speaker": {"rich_text": rich(notes.speaker)},
        "Channel": {"select": {"name": video.channel.replace(",", " ")}},
        "Published": {"date": {"start": video.published_at.isoformat()}},
        "Duration (min)": {"number": round(video.duration_s / 60)},
        "Topics": {"multi_select": [{"name": t} for t in topics if t]},
        "Model": {"select": {"name": digest.model}},
    }


def is_finished(page: dict) -> bool:
    status = page["properties"]["Status"]["select"]
    return bool(status) and status["name"] != "Queued"


class NotionPublisher:
    name = "notion"

    def __init__(self, database: NotionDatabase):
        self._database = database
        self._client = database.client

    def find(self, video_id: str) -> str | None:
        return next((p["url"] for p in self._pages(video_id) if is_finished(p)), None)

    def publish(self, digest: Digest) -> str:
        pages = self._pages(digest.video.id)
        finished = next((p for p in pages if is_finished(p)), None)
        if finished:
            return finished["url"]

        # Reuse an unfinished page (from an interrupted run) or the reader's queued row.
        page = pages[0] if pages else self._queued_row(digest.video.id)
        if page:
            for child in self._client.results("GET", f"blocks/{page['id']}/children"):
                self._client.request("DELETE", f"blocks/{child['id']}")
            page = self._client.request(
                "PATCH", f"pages/{page['id']}", json={"properties": properties(digest)}
            )
        else:
            body = {"parent": {"database_id": self._database.id}, "properties": properties(digest)}
            page = self._client.request("POST", "pages", json=body)

        blocks = page_blocks(digest)
        for start in range(0, len(blocks), BLOCKS_PER_REQUEST):
            chunk = {"children": blocks[start : start + BLOCKS_PER_REQUEST]}
            self._client.request("PATCH", f"blocks/{page['id']}/children", json=chunk)

        # Set last: a page without this status is incomplete and gets rewritten.
        done = {"properties": {"Status": {"select": {"name": "Unread"}}}}
        self._client.request("PATCH", f"pages/{page['id']}", json=done)
        return page["url"]

    def _pages(self, video_id: str) -> list[dict]:
        return self._database.query({"property": "Video ID", "rich_text": {"equals": video_id}})

    def _queued_row(self, video_id: str) -> dict | None:
        for page in self._database.queued():
            if video_id_from_url(page["properties"]["URL"]["url"] or "") == video_id:
                return page
        return None
