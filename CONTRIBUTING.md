# Contributing

These rules apply to people and to AI agents.

- Work on a branch and open a pull request. Do not push to `main`. Only the owner merges.
- Never print, log or commit keys, tokens or the content of `.env`.
- Say so clearly in the pull request if a change touches `.github/workflows/`, dependencies or the use of keys.
- Do not start the `digest` workflow unless the owner asks. It uses API credits and writes to Notion.
- Before you push, run:

  ```bash
  uv sync --locked && uv run ruff check . && uv run ruff format --check . && uv run pytest -q
  ```

See [README.md](README.md) for setup and architecture.
