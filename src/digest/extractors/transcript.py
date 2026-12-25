"""Slides and transcript of a talk from ai.engineer, which publishes them for AI Engineer talks."""

import logging
import re

import httpx

log = logging.getLogger(__name__)
# The site adds its own title, caption and image description to each slide. They are not the speaker's words.
SITE_TITLE = re.compile(r"^### .*\n+(?:(?!\[\d|###).+\n+)?", re.MULTILINE)
IMAGE_DESCRIPTION = re.compile(r"(?<=\)) \[.*\]\(https://assets\.ai\.engineer/\S+\)")


def fetch_transcript(video_id: str, get=httpx.get) -> str | None:
    """The slides and the full transcript, or None if the site does not have them."""
    try:
        response = get(f"https://ai.engineer/talks/{video_id}.md", timeout=30, follow_redirects=True)
    except httpx.HTTPError as error:
        log.warning("Cannot get the transcript of %s: %s", video_id, error)
        return None
    if response.status_code != 200:
        if response.status_code != 404:
            log.warning("Cannot get the transcript of %s: HTTP %s", video_id, response.status_code)
        return None
    page = "\n" + response.text
    transcript = page.find("\n## Full transcript\n")
    if transcript == -1:
        return None
    # The text before the slides is an article by the site, not the words of the speaker.
    slides = page.find("\n## Slides\n")
    if slides == -1:
        return page[transcript:].strip()
    slide_text = SITE_TITLE.sub("### Slide\n\n", page[slides:transcript])
    return (IMAGE_DESCRIPTION.sub("", slide_text) + page[transcript:]).strip()
