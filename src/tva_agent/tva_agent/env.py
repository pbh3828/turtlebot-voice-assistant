"""~/.tva/.env 비밀 정보 읽기 (07 10.3). 키 값은 로그에 남기지 않는다."""
import os
from pathlib import Path

ENV_PATH = Path(os.path.expanduser('~/.tva/.env'))


def load_env(path: Path = ENV_PATH) -> list:
    """KEY=VALUE 줄을 환경변수로 넣는다. 이미 있는 값은 덮어쓰지 않는다.

    반환값: 읽은 키 이름 목록 (값은 돌려주지 않는다).
    """
    names = []
    try:
        text = Path(path).read_text(encoding='utf-8')
    except FileNotFoundError:
        return names
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        key, value = line.split('=', 1)
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if key and value:
            os.environ.setdefault(key, value)
            names.append(key)
    return names
