from datetime import UTC, datetime

from conftest import make_notes, make_video

from digest.extractors.base import CreditsExhausted, ModelUnavailable, QuotaExhausted
from digest.models import Digest
from digest.pipeline import Pipeline, select
from digest.state import State

NOW = datetime(2026, 12, 8, 12, tzinfo=UTC)


class Extractor:
    def __init__(self, errors=None):
        self.errors = errors or {}
        self.calls = []

    def extract(self, video):
        self.calls.append(video.id)
        if video.id in self.errors:
            raise self.errors[video.id]
        return Digest(video=video, notes=make_notes(), model="m")


class Publisher:
    name = "fake"

    def __init__(self):
        self.pages = {}

    def find(self, video_id):
        return self.pages.get(video_id)

    def publish(self, digest):
        self.pages[digest.video.id] = f"page/{digest.video.id}"
        return self.pages[digest.video.id]


def build(tmp_path, extractor, publisher, **options):
    state = State(tmp_path / "state.json", now=lambda: NOW)
    options = {"daily_limit": 10, "daily_max_seconds": 3600 * 8} | options
    return Pipeline(extractor, [publisher], state, **options), state


def work(*ids):
    return [(make_video(i), False) for i in ids]


def test_second_run_does_not_duplicate(tmp_path):
    extractor, publisher = Extractor(), Publisher()
    pipeline, state = build(tmp_path, extractor, publisher)
    pipeline.run(work("a"))
    reloaded = State(state.path, now=lambda: NOW)
    assert select([], [make_video("a")], reloaded) == []
    assert pipeline.run(work("a")).already_done
    assert extractor.calls == ["a"]


def test_one_failure_does_not_stop_the_run_and_is_limited_to_three_attempts(tmp_path):
    pipeline, state = build(tmp_path, Extractor({"a": ValueError("bad")}), Publisher())
    report = pipeline.run(work("a", "b"))
    assert len(report.failed) == len(report.published) == 1
    assert not state.is_settled("a")
    pipeline.run(work("a"))
    pipeline.run(work("a"))
    assert state.is_settled("a")


def test_quota_stops_the_run(tmp_path):
    extractor = Extractor({"a": QuotaExhausted("done")})
    pipeline, state = build(tmp_path, extractor, Publisher())
    assert len(pipeline.run(work("a", "b")).deferred) == 2
    assert extractor.calls == ["a"] and state.data["videos"] == {}


def test_no_credits_stops_the_run_and_is_reported(tmp_path):
    extractor = Extractor({"a": CreditsExhausted("no credits")})
    pipeline, state = build(tmp_path, extractor, Publisher())
    report = pipeline.run(work("a", "b"))
    assert report.blocked == "no credits" and "Blocked: no credits" in report.summary()
    assert len(report.deferred) == 2
    assert extractor.calls == ["a"] and state.data["videos"] == {}


def test_unavailable_model_does_not_count_as_an_attempt(tmp_path):
    errors = {i: ModelUnavailable("busy") for i in "abc"}
    extractor = Extractor(errors)
    pipeline, state = build(tmp_path, extractor, Publisher())
    assert len(pipeline.run(work("a", "b", "c")).deferred) == 3
    assert extractor.calls == ["a", "b"] and state.data["videos"] == {}


def test_daily_limit_covers_several_runs(tmp_path):
    pipeline, _ = build(tmp_path, Extractor(), Publisher(), daily_limit=1)
    pipeline.run(work("a"))
    assert len(pipeline.run(work("b")).deferred) == 1


def test_dry_run_writes_nothing(tmp_path):
    publisher, printed = Publisher(), []
    pipeline, state = build(tmp_path, Extractor(), publisher, dry_run=True, output=printed.append)
    pipeline.run(work("a"))
    assert printed and not publisher.pages and not state.path.exists()


def test_selection_filters_automatic_videos_only(tmp_path):
    state = State(tmp_path / "state.json", now=lambda: NOW)
    discovered = [
        make_video("late", day=3),
        make_video("early", day=2),
        make_video("short", duration_s=60),
        make_video("long", duration_s=7200),
        make_video("live", live=True),
    ]
    chosen = select([make_video("manual", duration_s=7200)], discovered, state)
    assert [v.id for v, _ in chosen] == ["manual", "early", "late"]


def test_first_run_looks_back_48_hours(tmp_path):
    state = State(tmp_path / "state.json", now=lambda: NOW)
    assert (NOW - state.discovery_start()).total_seconds() == 48 * 3600


def test_a_single_video_run_does_not_set_the_starting_point(tmp_path):
    pipeline, state = build(tmp_path, Extractor(), Publisher())
    pipeline.run(work("a"))
    assert "since" not in State(state.path, now=lambda: NOW).data
