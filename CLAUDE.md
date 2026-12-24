# Working in this repository

- Never push to `main` and never merge a pull request. Work on a branch and open a pull request.
  The owner reviews and merges.
- Never print, log or commit keys, tokens or the content of `.env`. This repository is meant to be public.
- Say so clearly in the pull request if a change touches `.github/workflows/`, dependencies or the use of keys.
- Do not start the `digest` workflow unless the owner asks. It uses Gemini credits and writes to Notion.
- Before you push: `uv sync --locked && uv run ruff check . && uv run ruff format --check . && uv run pytest -q`
- See [README.md](README.md) for the architecture.
