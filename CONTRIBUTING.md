# Contributing to Commander

Install Python 3.12+ and [uv](https://docs.astral.sh/uv/getting-started/installation/).

```bash
uv sync --locked --python 3.12
uv run ruff format --check
uv run ruff check
uv run pyright
uv run pytest
uv build
```

Use conventional commits such as `fix: refuse input after focus loss`. Open a small pull
request that links its issue and describes the behavior and verification. Add automated
coverage for safety regressions and changes to the MCP contract.

Standard CI uses GitHub-hosted Ubuntu and Windows runners, and requires no game. Follow
the [local verification guide](docs/guides/local-setup.md) for desktop and game checks.
Share only evidence you have permission to distribute. Report game version, distribution,
display protocol, reproduction steps, and observed outcome. Keep recordings, credentials,
private configurations and proprietary assets outside the repository.
