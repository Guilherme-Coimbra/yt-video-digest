from datetime import UTC, datetime

import httpx
import pytest

from digest.sources.youtube import YouTubeClient, parse_duration, video_id_from_url


@pytest.mark.parametrize(
    "url",
    [
        "https://www.youtube.com/watch?v=O_zcc6Xl12g",
        "https://m.youtube.com/watch?v=O_zcc6Xl12g&t=10s",
        "https://youtu.be/O_zcc6Xl12g?si=x",
        "https://www.youtube.com/live/O_zcc6Xl12g",
    ],
)
def test_video_id_from_url(url):
    assert video_id_from_url(url) == "O_zcc6Xl12g"


@pytest.mark.parametrize("url", ["", "https://example.com/watch?v=O_zcc6Xl12g", "https://youtube.com/@x"])
def test_video_id_from_bad_url(url):
    assert video_id_from_url(url) is None


def test_parse_duration():
    assert parse_duration("PT17M32S") == 1052
    assert parse_duration("P1DT1H") == 90000
    assert parse_duration("P0D") == 0


def test_upload_ids_stop_at_old_page_and_keep_key_out_of_url():
    def item(video_id, date):
        return {"contentDetails": {"videoId": video_id, "videoPublishedAt": date}}

    pages = {
        "": {"items": [item("new", "2026-12-07T00:00:00Z")], "nextPageToken": "2"},
        "2": {"items": [item("old", "2026-01-01T00:00:00Z")], "nextPageToken": "3"},
    }

    def handler(request):
        assert "secret" not in str(request.url)
        return httpx.Response(200, json=pages[request.url.params["pageToken"]])

    client = YouTubeClient("secret", httpx.Client(transport=httpx.MockTransport(handler)))
    assert client.upload_ids("UCabc", datetime(2026, 12, 1, tzinfo=UTC)) == ["new"]
