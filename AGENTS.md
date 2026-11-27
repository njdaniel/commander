# Commander engineering instructions

- Commander is Nicholas Daniel's personal MIT-licensed project. The first adapter targets
  Combat Mission: Fortress Italy. Keep shared interfaces game-independent.
- Work through public desktop interfaces and use only game data the operator may share.
  Keep credentials, recordings, proprietary game files, and extracted assets out of commits.
- Any desktop input requires explicit attachment and current target validation. Keep raw inputs,
  semantic actions, visual evidence, and inference distinct.
- Run `uv sync --locked --python 3.12`, then `uv run ruff format --check`,
  `uv run ruff check`, `uv run pyright`, and `uv run pytest`. Use an isolated virtual
  desktop for automated native input tests.
- Review [architecture decisions](docs/adr/) when changing module boundaries or safety behavior.
  Document changed tradeoffs with an ADR. Use conventional commits and small, focused pull requests.
