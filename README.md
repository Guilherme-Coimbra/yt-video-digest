# yt-video-digest

Turns new talks from engineering YouTube channels into short study notes in Notion.
It runs in GitHub Actions, so no local machine has to be on.

Gemini reads the public YouTube URL directly (audio and video). The notes record what the talk says
and shows, with timestamp links, in a style based on ASD-STE100 Simplified Technical English.

## How it works

```
sources ──> pipeline ──> extractor ──> publishers
   │            │
   │            └── state (processed videos, daily usage)
   ├── YouTube channel uploads
   └── Notion rows with Status = Queued
```

| Path | Responsibility |
|---|---|
| `src/digest/sources/` | Find videos. `Source` protocol. |
| `src/digest/extractors/` | Make notes from a video. Gemini calls, retries, model fallback, prompt. |
| `src/digest/publishers/` | Write notes to a destination. `Publisher` protocol. |
| `src/digest/pipeline.py` | Select, limit, process, record. |
| `src/digest/state.py` | One JSON file. |
| `src/digest/cli.py` | Command line and wiring. |

## Setup

Requirements: [uv](https://docs.astral.sh/uv/), a Gemini API key, a YouTube Data API v3 key,
and a Notion internal integration that is connected to one page.

```bash
cp .env.example .env      # fill in the four required values
uv sync
uv run digest setup-notion
```

For GitHub Actions, add the same four values as repository secrets.
The daily run starts at 06:00 Europe/Lisbon. Change it in `schedule` in `.github/workflows/digest.yml`.

## Use

```bash
uv run digest run                       # queued videos, then new channel videos
uv run digest run --limit 1
uv run digest run --video-url URL       # one video, of any length
uv run digest run --dry-run --limit 1   # print only; this still uses Gemini quota
```

From a phone:

- **Queue an older video:** add a row to the Notion database with the `URL` and `Status = Queued`.
  The next scheduled run, or a manual run with an empty link, processes it.
- **Process one now:** GitHub, Actions, `digest`, "Run workflow", paste the link.

## Rules

- Automatic runs take videos of 3 to 60 minutes. They skip live and scheduled streams.
- At most 10 videos and 8 hours of video per day (the free-tier limit for YouTube input).
- The first channel listing looks back 48 hours. Later runs look back at most 14 days.
- A video that fails 3 times is not tried again automatically. Overload and quota errors do not count.
- A video that already has a Notion page is not processed again. To regenerate it, delete the page
  and run with `--video-url`.
- Cloud runs keep state on the `state` branch.

## Extend

- **Another channel:** add a `[[channels]]` block to `channels.toml`.
- **Another source or destination:** implement `Source` or `Publisher` and add it in `cli.py`.
- **Another model:** set `GEMINI_MODEL` or `GEMINI_FALLBACK_MODEL` (repository variables in Actions).

## Limits of the notes

The notes are AI-generated. Check anything that matters against the video.

- The model cannot read small text in charts and tables reliably. The prompt tells it to list those
  slides with timestamps instead. See [docs/EVALUATION.md](docs/EVALUATION.md).
- Output differs between runs, and a run can leave out details.
- The language rules are instructions to the model. The code only warns about long sentences,
  contractions, semicolons and some `-ing` starts. It is not an ASD-STE100 compliance check.

## Develop

```bash
uv run pytest
uv run ruff check . && uv run ruff format --check .
```
