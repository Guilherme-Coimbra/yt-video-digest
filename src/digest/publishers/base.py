from typing import Protocol

from digest.models import Digest


class Publisher(Protocol):
    name: str

    def find(self, video_id: str) -> str | None:
        """URL of the finished entry for this video, if there is one."""
        ...

    def publish(self, digest: Digest) -> str:
        """Publish and return the entry URL. Must be safe to repeat."""
        ...
