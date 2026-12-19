"""일정 저장소 (자체 캘린더, 2026-12-19 Google Calendar 대체).

~/.tva/data/events.json 하나를 에이전트(말로 추가·조회)와 웹 캘린더(monitor_node)가
같이 쓴다. 서로 다른 프로세스라서 파일 잠금(flock)을 걸고, 읽을 때마다 파일에서 새로 읽는다.

일정 한 개:
    {"id": 1, "date": "2026-12-20", "time": "15:00" | null(종일),
     "title": "치과", "notify": 10(분 전 알림, 0이면 안 함), "memo": ""}
"""
import fcntl
import json
import os
import re
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import List, Optional, Tuple

from .timeutil import KST

DEFAULT_PATH = Path(os.path.expanduser('~/.tva/data/events.json'))
DATE_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
TIME_RE = re.compile(r'^\d{1,2}:\d{2}$')
MAX_EVENTS = 1000


class EventError(ValueError):
    pass


def parse_date(value) -> str:
    s = str(value or '').strip()
    if not DATE_RE.match(s):
        raise EventError(f'날짜 형식은 YYYY-MM-DD: {s!r}')
    try:
        date.fromisoformat(s)
    except ValueError as e:
        raise EventError(f'없는 날짜: {s}') from e
    return s


def parse_time(value) -> Optional[str]:
    if value is None:
        return None
    s = str(value).strip()
    if s in ('', '종일', 'null', 'None'):
        return None
    if not TIME_RE.match(s):
        raise EventError(f'시각 형식은 HH:MM: {s!r}')
    h, m = map(int, s.split(':'))
    if not (0 <= h <= 23 and 0 <= m <= 59):
        raise EventError(f'없는 시각: {s}')
    return f'{h:02d}:{m:02d}'


def clean(data: dict, base: Optional[dict] = None) -> dict:
    """입력을 검사해 저장할 형태로 만든다. base가 있으면 주어진 항목만 바꾼다."""
    ev = dict(base or {})
    if 'date' in data or base is None:
        ev['date'] = parse_date(data.get('date'))
    if 'time' in data or base is None:
        ev['time'] = parse_time(data.get('time'))
    if 'title' in data or base is None:
        title = str(data.get('title') or '').strip()
        if not title:
            raise EventError('일정 이름이 비어 있음')
        if len(title) > 100:
            raise EventError('일정 이름은 100자까지')
        ev['title'] = title
    if 'notify' in data or base is None:
        try:
            notify = int(data.get('notify', 10) if data.get('notify') is not None else 10)
        except (TypeError, ValueError) as e:
            raise EventError('알림은 분 단위 숫자') from e
        if not 0 <= notify <= 1440:
            raise EventError('알림은 0분에서 1440분 전까지')
        ev['notify'] = notify
    if 'memo' in data or base is None:
        ev['memo'] = str(data.get('memo') or '').strip()[:500]
    return ev


def start_of(ev: dict) -> Optional[datetime]:
    if not ev.get('time'):
        return None
    return datetime.fromisoformat(f"{ev['date']}T{ev['time']}").replace(tzinfo=KST)


def sort_key(ev: dict) -> Tuple[str, str, int]:
    return ev['date'], ev.get('time') or '', ev['id']


class EventStore:
    def __init__(self, path: Path = DEFAULT_PATH) -> None:
        self.path = Path(path)

    @contextmanager
    def _locked(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path.with_suffix('.lock'), 'w') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(lock, fcntl.LOCK_UN)

    def _read(self) -> List[dict]:
        try:
            with open(self.path, encoding='utf-8') as f:
                data = json.load(f)
            return data if isinstance(data, list) else []
        except (FileNotFoundError, json.JSONDecodeError):
            return []

    def _write(self, events: List[dict]) -> None:
        tmp = self.path.with_suffix('.json.tmp')
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(sorted(events, key=sort_key), f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.path)

    # ------------------------------------------------------------ 조회
    def all(self) -> List[dict]:
        with self._locked():
            return sorted(self._read(), key=sort_key)

    def between(self, start: str, end: str) -> List[dict]:
        """start~end 날짜(포함) 사이 일정."""
        start, end = parse_date(start), parse_date(end)
        return [e for e in self.all() if start <= e['date'] <= end]

    def get(self, event_id: int) -> Optional[dict]:
        return next((e for e in self.all() if e['id'] == event_id), None)

    # ------------------------------------------------------------ 변경
    def add(self, data: dict) -> dict:
        ev = clean(data)
        with self._locked():
            events = self._read()
            if len(events) >= MAX_EVENTS:
                raise EventError(f'일정은 {MAX_EVENTS}개까지')
            ev['id'] = max((e['id'] for e in events), default=0) + 1
            events.append(ev)
            self._write(events)
        return ev

    def update(self, event_id: int, data: dict) -> dict:
        with self._locked():
            events = self._read()
            for i, e in enumerate(events):
                if e['id'] == event_id:
                    new = clean(data, base=e)
                    new['id'] = event_id
                    events[i] = new
                    self._write(events)
                    return new
        raise EventError(f'{event_id}번 일정 없음')

    def delete(self, event_id: int) -> dict:
        with self._locked():
            events = self._read()
            for e in events:
                if e['id'] == event_id:
                    self._write([x for x in events if x['id'] != event_id])
                    return e
        raise EventError(f'{event_id}번 일정 없음')

    # ------------------------------------------------------------ 알림
    def due_notifications(self, now: datetime, done: set) -> List[dict]:
        """알림 시각이 지났고 아직 시작 전인 일정. done에 (id, 날짜, 시각)을 넣어 한 번만 알린다."""
        out = []
        for e in self.between(now.date().isoformat(), (now.date() + timedelta(days=1)).isoformat()):
            start = start_of(e)
            if start is None or not e.get('notify'):
                continue
            key = (e['id'], e['date'], e['time'])
            if key in done:
                continue
            if start - timedelta(minutes=e['notify']) <= now < start:
                done.add(key)
                out.append(e)
        return out


def notify_sentence(ev: dict, now: datetime) -> str:
    start = start_of(ev)
    minutes = max(1, round((start - now).total_seconds() / 60))
    when = f'{minutes}분 뒤' if minutes < 60 else f'{minutes // 60}시간 {minutes % 60}분 뒤'.replace(' 0분', '')
    return f'{when} {ev["title"]} 일정이 있어요.'
