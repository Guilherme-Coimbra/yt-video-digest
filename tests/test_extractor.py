import httpx2
import pytest
from conftest import make_notes, make_video
from google.genai import errors

from digest.extractors.base import CreditsExhausted, ModelUnavailable, QuotaExhausted
from digest.extractors.gemini import GeminiExtractor, valid_moments
from digest.models import Moment


def api_error(code, message=""):
    return errors.APIError(code, {"error": {"code": code, "message": message}})


class FakeExtractor(GeminiExtractor):
    def __init__(self, *outcomes):
        super().__init__(client=None, model="main", sleep=lambda _: None)
        self.outcomes = outcomes
        self.calls = 0

    def _generate(self, video):
        outcome = self.outcomes[min(self.calls, len(self.outcomes) - 1)]
        self.calls += 1
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


DAILY_QUOTA = api_error(429, "GenerateRequestsPerDayPerProjectPerModel")


@pytest.mark.parametrize("problem", [api_error(503), httpx2.ReadTimeout("slow")])
def test_temporary_problem_is_retried_then_waits_for_a_later_run(problem):
    extractor = FakeExtractor(problem)
    with pytest.raises(ModelUnavailable):
        extractor.extract(make_video())
    assert extractor.calls == 3


def test_retry_can_succeed():
    extractor = FakeExtractor(api_error(503), make_notes())
    assert extractor.extract(make_video()).model == "main"
    assert extractor.calls == 2


@pytest.mark.parametrize(
    ("problem", "expected"),
    [
        (DAILY_QUOTA, QuotaExhausted),
        (api_error(402), CreditsExhausted),
        (api_error(403), errors.APIError),
    ],
)
def test_lasting_problem_is_not_retried(problem, expected):
    extractor = FakeExtractor(problem)
    with pytest.raises(expected):
        extractor.extract(make_video())
    assert extractor.calls == 1


def test_invalid_timestamps_are_dropped():
    moments = [Moment(timestamp=t, label="x") for t in ("00:10", "99:00", "soon")]
    assert [m.timestamp for m in valid_moments(moments, 600)] == ["00:10"]
