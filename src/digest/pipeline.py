"""Select videos, extract notes, publish them and record the result."""

import logging
from dataclasses import dataclass, field

from digest import ste
from digest.extractors.base import CreditsExhausted, Extractor, ModelUnavailable, QuotaExhausted
from digest.models import Video
from digest.publishers.base import Publisher
from digest.render import to_markdown
from digest.state import State

log = logging.getLogger(__name__)
MIN_SECONDS = 3 * 60
MAX_SECONDS = 60 * 60
MAX_UNAVAILABLE_IN_A_ROW = 2


@dataclass
class Report:
    dry_run: bool = False
    published: list[str] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)
    deferred: list[str] = field(default_factory=list)
    already_done: list[str] = field(default_factory=list)
    blocked: str | None = None  # a problem that the owner must fix

    def summary(self) -> str:
        parts = [f"### Blocked: {self.blocked}"] if self.blocked else []
        for name in ("published", "already_done", "failed", "deferred"):
            items = getattr(self, name)
            title = "Printed (dry run)" if self.dry_run and name == "published" else name.replace("_", " ")
            parts.append(f"### {title[0].upper() + title[1:]}: {len(items)}")
            parts += [f"- {item}" for item in items]
        return "\n".join(parts) + "\n"


def select(requested: list[Video], discovered: list[Video], state: State) -> list[tuple[Video, bool]]:
    """Order the work. Each item is (video, was it requested by the reader)."""
    chosen = {v.id: (v, True) for v in requested if not v.live}
    for video in sorted(discovered, key=lambda v: v.published_at):
        fits = MIN_SECONDS <= video.duration_s <= MAX_SECONDS and not video.live
        if fits and video.id not in chosen and not state.is_settled(video.id):
            chosen[video.id] = (video, False)
    return list(chosen.values())


class Pipeline:
    def __init__(
        self,
        extractor: Extractor,
        publishers: list[Publisher],
        state: State,
        daily_limit: int,
        daily_max_seconds: int,
        dry_run: bool = False,
        output=print,
    ):
        self._extractor = extractor
        self._publishers = publishers
        self._state = state
        self._daily_limit = daily_limit
        self._daily_max_seconds = daily_max_seconds
        self._dry_run = dry_run
        self._output = output

    def run(self, work: list[tuple[Video, bool]], limit: int | None = None) -> Report:
        report = Report(dry_run=self._dry_run)
        handled = unavailable = 0
        stopped = False
        for video, _requested in work:
            label = f"{video.title} ({video.url})"
            if stopped or (limit is not None and handled >= limit):
                report.deferred.append(label)
                continue
            try:
                if not self._dry_run and self._already_published(video):
                    report.already_done.append(label)
                    continue
                videos, seconds = self._state.usage_today()
                if videos >= self._daily_limit or seconds + video.duration_s > self._daily_max_seconds:
                    report.deferred.append(label)
                    continue
                handled += 1
                self._process(video)
                report.published.append(label)
                unavailable = 0
            except QuotaExhausted as error:
                log.warning("%s", error)
                report.deferred.append(label)
                stopped = True
            except CreditsExhausted as error:
                log.error("%s", error)
                report.deferred.append(label)
                report.blocked = str(error)
                stopped = True
            except ModelUnavailable as error:
                log.warning("Model unavailable for %s: %s", video.id, error)
                report.deferred.append(label)
                unavailable += 1
                stopped = unavailable >= MAX_UNAVAILABLE_IN_A_ROW
            except Exception as error:  # one bad video must not stop the others
                log.exception("Failed: %s", video.id)
                report.failed.append(f"{label}: {type(error).__name__}")
                if not self._dry_run:
                    self._state.record_failure(video.id, video.title, f"{type(error).__name__}: {error}")
                    self._state.save()
        if not self._dry_run:
            self._state.save()
        return report

    def _already_published(self, video: Video) -> bool:
        """Ask the destinations, which also covers a crash before the state was saved."""
        urls = {p.name: p.find(video.id) for p in self._publishers}
        if not all(urls.values()):
            return False
        self._state.record_published(video.id, video.title, urls, model=None)
        return True

    def _process(self, video: Video) -> None:
        log.info("Extracting: %s", video.title)
        digest = self._extractor.extract(video)
        for problem in ste.violations(digest.notes):
            log.warning("STE check, %s: %s", video.id, problem)
        if self._dry_run:
            self._output(to_markdown(digest))
            return
        self._state.add_usage(video.duration_s)
        self._state.save()
        urls = {p.name: p.publish(digest) for p in self._publishers}
        self._state.record_published(video.id, video.title, urls, digest.model)
        self._state.save()
        log.info("Published: %s", ", ".join(urls.values()))
