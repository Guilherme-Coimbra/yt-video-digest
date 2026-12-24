"""Command line entry point."""

import argparse
import logging
import os
from pathlib import Path

from digest.config import load_channels, load_settings
from digest.extractors.gemini import GeminiExtractor, create_client
from digest.notion import NotionClient, NotionDatabase
from digest.pipeline import Pipeline, select
from digest.publishers.notion import NotionPublisher
from digest.sources.notion_queue import NotionQueueSource
from digest.sources.youtube import YouTubeChannelSource, YouTubeClient, video_id_from_url
from digest.state import State


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="digest", description="Notes from engineering talks.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("setup-notion", help="create the Notion database")
    run = commands.add_parser("run", help="process new and queued videos")
    run.add_argument("--dry-run", action="store_true", help="print the notes, write nothing (uses quota)")
    run.add_argument("--limit", type=int, help="maximum videos in this run")
    run.add_argument("--video-url", help="process only this video, of any length")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    for noisy in ("httpx", "httpx2", "google_genai"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    settings = load_settings()
    database = NotionDatabase(NotionClient(settings.notion_token), settings.notion_parent_page_id)
    if args.command == "setup-notion":
        print(f"Database ready: {database.create()}")
        return

    youtube = YouTubeClient(settings.youtube_api_key)
    state = State(settings.state_path)
    requested, discovered = [], []
    if args.video_url:
        video_id = video_id_from_url(args.video_url)
        requested = youtube.videos([video_id]) if video_id else []
        if not requested:
            raise SystemExit("This is not the link of a public YouTube video.")
    else:
        since = state.discovery_start()
        if not args.dry_run:
            requested = NotionQueueSource(database, youtube).discover(since)
        for channel in load_channels():
            try:
                discovered += YouTubeChannelSource(youtube, channel.channel_id).discover(since)
            except Exception:  # one broken channel must not hide the others
                logging.exception("Cannot list channel %s", channel.name)

    pipeline = Pipeline(
        extractor=GeminiExtractor(create_client(settings.gemini_api_key), settings.models),
        publishers=[NotionPublisher(database)],
        state=state,
        daily_limit=settings.daily_limit,
        daily_max_seconds=settings.daily_max_seconds,
        dry_run=args.dry_run,
    )
    work = select(requested, discovered, state)
    if not work:
        logging.info("No new videos.")
    report = pipeline.run(work, limit=args.limit)

    summary = report.summary()
    print(summary)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a") as handle:
            handle.write(summary)
    if report.failed or report.blocked:
        raise SystemExit(1)
