"""Local storage for private session evidence."""

from pathlib import Path
from uuid import UUID, uuid4

from commander.models import AuditEntry


class LocalArtifacts:
    def __init__(self, root: Path, session_id: UUID) -> None:
        self.directory = root / str(session_id)
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=False)

    def save_png(self, png: bytes) -> str:
        path = self.directory / f"{uuid4()}.png"
        with path.open("xb") as file:
            file.write(png)
        return str(path)

    def append_audit(self, entry: AuditEntry) -> None:
        with (self.directory / "actions.jsonl").open("a", encoding="utf-8") as file:
            file.write(entry.model_dump_json() + "\n")
