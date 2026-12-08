from datetime import datetime
from typing import Protocol

from digest.models import Video


class Source(Protocol):
    def discover(self, since: datetime) -> list[Video]:
        """Videos from this source that may need notes."""
        ...
