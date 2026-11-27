# ADR 0001 · Use a typed Python modular monolith

Status: Accepted for Alpha 0.1

Use Python 3.12+, uv and a committed lockfile. Use Pydantic for boundary records and validation,
Typer for CLI entry points, and structural protocols for platform, capture and game components.
The session owns execution policy and accepts dependencies explicitly. A single deployment
simplifies local setup and avoids introducing network trust or coordination problems.

Use pytest, Ruff and strict Pyright in CI. Contain the dynamically typed Xlib binding at the
adapter and harness boundary. Adopt MSS for PNG capture and python-xlib on Linux for native
window metadata and XTEST, so the same display provides focus and input checks. PyAutoGUI's
portable input surface alone does not supply these focus and identity checks.

Alpha does not need OpenCV, OCR, Polars, or an experiment database. Evaluate OpenCV and Tesseract
against labeled images, SQLite against a run-manifest pilot, and Polars against the resulting
data volume. Retain a small typed interface surface until those pilots establish requirements.
