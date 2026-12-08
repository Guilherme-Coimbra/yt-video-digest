"""Plain-text layout of a digest, shared by the dry run and the Notion publisher."""

from digest.models import Digest, Moment

DISCLAIMER = "AI-generated from the video. Check figures against the slides."


def sections(digest: Digest) -> list[tuple[str, str, list]]:
    """(heading, kind, items) in reading order. Empty sections are left out."""
    n = digest.notes
    layout = [
        ("Problem", "text", [n.problem] if n.problem else []),
        ("Thesis", "text", [n.thesis] if n.thesis else []),
        ("Architecture and mechanisms", "bullets", n.architecture),
        ("Trade-offs and constraints", "bullets", n.tradeoffs),
        ("Failures and lessons", "bullets", n.lessons),
        ("Numbers in the talk", "bullets", n.numbers),
        ("Key moments", "moments", n.key_moments),
        ("Slides to open", "moments", n.slides),
        ("References", "text", [", ".join(n.references)] if n.references else []),
    ]
    return [section for section in layout if section[2]]


def moment_url(digest: Digest, moment: Moment) -> str:
    return f"{digest.video.url}&t={moment.seconds}s"


def to_markdown(digest: Digest) -> str:
    video = digest.video
    lines = [
        f"# {video.title}",
        f"*{DISCLAIMER}*",
        f"{digest.notes.speaker} | {video.channel} | {video.url} | {digest.model}",
    ]
    for heading, kind, items in sections(digest):
        lines += ["", f"## {heading}"]
        if kind == "text":
            lines += items
        elif kind == "bullets":
            lines += [f"- {item}" for item in items]
        else:
            lines += [f"- [{m.timestamp}]({moment_url(digest, m)}) {m.label}" for m in items]
    lines += ["", "Topics: " + ", ".join(digest.notes.topics)]
    return "\n".join(lines) + "\n"
