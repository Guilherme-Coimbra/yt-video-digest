"""Videos that the reader queued by hand as Notion rows with Status = Queued."""

import logging
from datetime import datetime

from digest.notion import NotionDatabase
from digest.sources.youtube import YouTubeClient, video_id_from_url

log = logging.getLogger(__name__)


class NotionQueueSource:
    def __init__(self, database: NotionDatabase, youtube: YouTubeClient):
        self._database = database
        self._youtube = youtube

    def discover(self, since: datetime):
        """`since` does not apply: a queued video can be of any age."""
        ids = []
        for page in self._database.queued():
            video_id = video_id_from_url(page["properties"]["URL"]["url"] or "")
            if video_id:
                ids.append(video_id)
            else:
                log.warning("Queued row without a valid YouTube link: %s", page["url"])
        return self._youtube.videos(list(dict.fromkeys(ids)))
