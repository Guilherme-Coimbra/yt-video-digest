from datetime import UTC, datetime

import pytest

from digest.models import Digest, Moment, Notes, Video


def make_video(video_id="abcdefghijk", duration_s=600, live=False, day=1) -> Video:
    return Video(
        id=video_id,
        title=f"Talk {video_id}",
        channel="AI Engineer",
        published_at=datetime(2026, 12, day, tzinfo=UTC),
        duration_s=duration_s,
        live=live,
    )


def make_notes(**changes) -> Notes:
    values = dict(
        speaker="Ada",
        problem="Agents make errors.",
        thesis="Use checks.",
        architecture=["A linter reads the code."],
        tradeoffs=[],
        lessons=["Verify the output."],
        numbers=[],
        key_moments=[Moment(timestamp="01:05", label="Start")],
        slides=[],
        references=["TLA+"],
        topics=["agents"],
    )
    return Notes(**(values | changes))


@pytest.fixture
def digest() -> Digest:
    return Digest(video=make_video(), notes=make_notes(), model="test-model")
