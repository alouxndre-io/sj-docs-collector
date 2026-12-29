# Contributing

Thanks for your interest in improving sj-docs-collector.

## Reporting problems

Open an issue with:

- what you ran (the command, without personal paths if you prefer),
- what happened, including the tool's output,
- your operating system and Python version.

**Never post** receipts, receipt or booking IDs, `.sj-docs-collector.json`, HAR files,
access or refresh tokens, cookies, or the `Ocp-Apim-Subscription-Key` value. Remove them
from logs and screenshots first.

## Making changes

1. Fork the repository and create a branch.
2. Set up a development environment with [uv](https://docs.astral.sh/uv/):
   ```bash
   uv sync
   ```
3. Make your change and add tests for new behaviour. Tests must not call SJ; use the
   fake transport in `tests/test_api.py` or monkeypatch the `api` functions as in
   `tests/test_cli.py`.
4. Check your work:
   ```bash
   uv run pytest
   uv run ruff check .
   uv run ruff format .
   ```
   If you change dependencies, use `uv add` or `uv remove` and commit the updated `uv.lock`.
5. Add a line to `CHANGELOG.md` under an `Unreleased` heading and open a pull request.

## Working with SJ's API

The tool relies on undocumented endpoints used by sj.se. When investigating a change on
SJ's side, use your browser's developer tools on your own account, and keep the number
of requests low.
