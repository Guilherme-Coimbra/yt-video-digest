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
    def __init__(self, outcomes):
        super().__init__(client=None, models=("main", "backup"), sleep=lambda _: None)
        self.outcomes = outcomes
        self.calls = []

    def _generate(self, model, video):
        self.calls.append(model)
        outcome = self.outcomes[model]
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def test_overload_is_retried_then_waits_for_a_later_run():
    extractor = FakeExtractor({"main": api_error(503), "backup": make_notes()})
    with pytest.raises(ModelUnavailable):
        extractor.extract(make_video())
    assert extractor.calls == ["main"] * 3


def test_daily_quota_uses_backup():
    quota = api_error(429, "GenerateRequestsPerDayPerProjectPerModel")
    extractor = FakeExtractor({"main": quota, "backup": make_notes()})
    assert extractor.extract(make_video()).model == "backup"


def test_daily_quota_skips_model_without_retry():
    quota = api_error(429, "GenerateRequestsPerDayPerProjectPerModel")
    extractor = FakeExtractor({"main": quota, "backup": quota})
    with pytest.raises(QuotaExhausted):
        extractor.extract(make_video())
    assert extractor.calls == ["main", "backup"]


def test_no_credits_stops_without_retry_or_backup():
    extractor = FakeExtractor({"main": api_error(402), "backup": make_notes()})
    with pytest.raises(CreditsExhausted):
        extractor.extract(make_video())
    assert extractor.calls == ["main"]


def test_bad_key_is_not_retried():
    extractor = FakeExtractor({"main": api_error(403), "backup": make_notes()})
    with pytest.raises(errors.APIError):
        extractor.extract(make_video())
    assert extractor.calls == ["main"]


def test_invalid_timestamps_are_dropped():
    moments = [Moment(timestamp=t, label="x") for t in ("00:10", "99:00", "soon")]
    assert [m.timestamp for m in valid_moments(moments, 600)] == ["00:10"]


def test_sdk_timeout_is_retried_then_uses_backup():
    extractor = FakeExtractor({"main": httpx2.ReadTimeout("slow"), "backup": make_notes()})
    assert extractor.extract(make_video()).model == "backup"
    assert extractor.calls == ["main"] * 3 + ["backup"]
