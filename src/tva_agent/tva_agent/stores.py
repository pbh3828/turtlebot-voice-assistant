"""메모·리마인더·사용자 위치 JSON 저장 (05 5.6)."""
import copy
import json
import os
import threading
from pathlib import Path
from typing import Any

DATA_DIR = Path(os.path.expanduser('~/.tva/data'))


class JsonStore:
    """임시 파일에 쓴 뒤 os.replace로 바꿔, 저장 중 꺼져도 파일이 깨지지 않게 한다."""

    def __init__(self, path: Path, default: Any) -> None:
        self.path = Path(path)
        self._default = default
        self._lock = threading.Lock()

    def load(self) -> Any:
        with self._lock:
            try:
                with open(self.path, encoding='utf-8') as f:
                    return json.load(f)
            except (FileNotFoundError, json.JSONDecodeError):
                return copy.deepcopy(self._default)

    def save(self, data: Any) -> None:
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(self.path.suffix + '.tmp')
            with open(tmp, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.path)


class Stores:
    def __init__(self, data_dir: Path = DATA_DIR) -> None:
        self.memos = JsonStore(data_dir / 'memos.json', [])
        self.reminders = JsonStore(data_dir / 'reminders.json', [])
        self.user_location = JsonStore(data_dir / 'user_location.json', {})
