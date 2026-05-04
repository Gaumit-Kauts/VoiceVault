import json
from pathlib import Path
from typing import Any


class JsonStore:
    def __init__(self, file_path: str | Path):
        self.file_path = Path(file_path)
        self.data = {
            "vaults": {},
            "media": {},
        }
        self._load()

    def _load(self) -> None:
        if not self.file_path.exists():
            self.file_path.parent.mkdir(parents=True, exist_ok=True)
            self.save()
            return

        raw = self.file_path.read_text(encoding="utf-8").strip()
        if not raw:
            self.save()
            return

        loaded = json.loads(raw)
        self.data["vaults"] = loaded.get("vaults", {})
        self.data["media"] = loaded.get("media", {})

    def save(self) -> None:
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        self.file_path.write_text(
            json.dumps(self.data, indent=2, sort_keys=True),
            encoding="utf-8",
        )

    def get(self, key: str) -> Any:
        return self.data[key]
