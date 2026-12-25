from typing import Protocol

from digest.models import Digest, Video


class QuotaExhausted(Exception):
    """The model has no quota left today. Stop the run."""


class CreditsExhausted(Exception):
    """The account has no prepaid credits. Stop the run and report it: the owner must act."""


class ModelUnavailable(Exception):
    """The service is overloaded or timed out. Not the video's fault: try on a later run."""


class Extractor(Protocol):
    def extract(self, video: Video) -> Digest: ...
