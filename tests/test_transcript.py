from types import SimpleNamespace

import httpx
import pytest
from conftest import make_notes, make_video

from digest.extractors import gemini
from digest.extractors.transcript import fetch_transcript

PAGE = "# Talk\n\nArticle by the site.\n\n## Slides\n\n### Title\n\n## Full transcript\n\n[0:13](url) Hello."


def responds(status, text=""):
    return lambda url, **_: httpx.Response(status, text=text)


def test_keeps_slides_and_transcript_without_the_article():
    text = fetch_transcript("abc", get=responds(200, PAGE))
    assert text.startswith("## Slides") and text.endswith("Hello.")


def test_removes_the_comments_of_the_site_from_the_slides():
    image = "(https://assets.ai.engineer/a/b.webp)"
    slides = (
        "### Ten machines share one Mac\n\nTen machines, says the site.\n\n"
        f"[26:24](https://youtu.be/x?t=1) [Ten [illegible] machines.]{image}\n\nLinux\nMac mini\n\n"
        f"### No caption\n\n[35:38](https://youtu.be/x?t=2) [A matrix (large).]{image}\n\nCompared\n\n"
        f"[36:00](https://youtu.be/x?t=3) [Second image.]{image}\n\nMore text\n\n"
    )
    page = f"# Talk\n\n## Slides\n\n{slides}## Full transcript\n\n[0:13](url) ### Hello."
    assert fetch_transcript("abc", get=responds(200, page)) == (
        "## Slides\n\n### Slide\n\n[26:24](https://youtu.be/x?t=1)\n\nLinux\nMac mini\n\n"
        "### Slide\n\n[35:38](https://youtu.be/x?t=2)\n\nCompared\n\n"
        "[36:00](https://youtu.be/x?t=3)\n\nMore text\n\n"
        "## Full transcript\n\n[0:13](url) ### Hello."
    )


def test_transcript_without_slides():
    text = fetch_transcript("abc", get=responds(200, PAGE.replace("## Slides", "## Other")))
    assert text.startswith("## Full transcript")


@pytest.mark.parametrize("get", [responds(404), responds(503), responds(200, "# Talk\n\nNo transcript.")])
def test_no_transcript(get):
    assert fetch_transcript("abc", get=get) is None


def test_network_error_is_no_transcript():
    def get(url, **_):
        raise httpx.ConnectTimeout("slow")

    assert fetch_transcript("abc", get=get) is None


@pytest.mark.parametrize("transcript", ["## Full transcript\n\nHello.", None])
def test_gemini_gets_the_transcript_or_else_the_video(monkeypatch, transcript):
    sent = {}

    def generate_content_stream(**request):
        sent.update(request)
        return [SimpleNamespace(text=make_notes().model_dump_json())]

    client = SimpleNamespace(models=SimpleNamespace(generate_content_stream=generate_content_stream))
    monkeypatch.setattr(gemini, "fetch_transcript", lambda video_id: transcript)
    video = make_video()
    gemini.GeminiExtractor(client, ("main",)).extract(video)
    talk, prompt = sent["contents"].parts
    assert talk.text == transcript
    assert (talk.file_data.file_uri if talk.file_data else None) == (None if transcript else video.url)
    assert ("previous part" in prompt.text) == bool(transcript)
    assert "{" not in prompt.text and video.title in prompt.text
