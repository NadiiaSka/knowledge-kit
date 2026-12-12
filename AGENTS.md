# Knowledge Kit project context

## Project

Knowledge Kit is a local Python web app that searches a personal Markdown/text
library and uses an AI agent to answer questions with passage citations. It
uses Python 3.10+ and the standard library only; do not add dependencies
without a clear requirement.

## Commands

- Run the app: `python -m kit`
- Run all tests: `python -m unittest`
- Run harness checks: `python -m unittest discover -s harness/checks -p "check_*.py" -t . -k Bronze`

## Main folders

- `kit/core/`: shared core logic for passages, library, search, answers, and storage.
- `kit/features/`: one feature module per page; feature modules are discovered automatically.
- `kit/testing/`: the fake AI agent used by tests.
- `tests/`: unit tests, with one test file per backlog card.
- `library/`: source notes; `library/workshop/` contains sample workshop documents.
- `data/`: application data, including the library index and feature data.
- `harness/`: the level 8 multi-agent harness and its checks.
- `workbook/`: workshop instructions and harness specifications.

## Backlog conventions

- Put core logic in `kit/core/`; put each feature in `kit/features/<slug>.py`.
- Use `_` instead of `-` in Python module names. Feature pages use the `/<slug>` route.
- Store feature data in `data/<slug>.json`; only core code changes `data/library.json`.
- Use the exact test filename specified by each backlog card. All tests must pass.
- Tests must not use the network or a real AI agent. Use saved fixtures and the fake agent.
- Escape all document and AI text before displaying it in pages.
- Show errors on the page without stopping the app.
- Keep parallel-safe cards isolated from other features and shared core modules.
- When documents are removed, features must retain their per-document data but hide
  data for documents absent from the library.

## Code style

- Follow existing Python patterns and type-safe standard-library code.
- Keep formatting compatible with Ruff’s 120-character line length and Python 3.10 target.
- Do not edit generated files or `__pycache__/` contents.
