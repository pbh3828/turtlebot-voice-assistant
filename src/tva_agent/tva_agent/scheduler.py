"""타이머·리마인더 스케줄러 (05 5.7).

- 타이머: 메모리에만 둔다. 재시작하면 사라진다.
- 리마인더: JsonStore(~/.tva/data/reminders.json)에 저장하고 시작할 때 복원한다.
  꺼져 있는 동안 시각이 지난 리마인더는 missed로 모아 시작 후 한 번 알린다.
- 알림 60초 전 사용자 자리로 출발하는 기능(SR-22)은 이동 도구(5.4)를 붙일 때 추가한다.
"""
import threading
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Callable, List, Literal, Optional

from .timeutil import KST, now_kst, spoken_time

MAX_TIMERS = 5
MAX_REMINDERS = 20


@dataclass
class Alarm:
    id: int
    kind: Literal['timer', 'reminder']
    due: datetime
    text: str
    minutes: int = 0
    place: Optional[str] = None
    departed: bool = False

    def to_json(self) -> dict:
        return {'id': self.id, 'time': self.due.isoformat(timespec='seconds'),
                'text': self.text, 'place': self.place}

    @classmethod
    def from_json(cls, d: dict) -> 'Alarm':
        due = datetime.fromisoformat(d['time'])
        if due.tzinfo is None:
            due = due.replace(tzinfo=KST)
        return cls(int(d['id']), 'reminder', due, str(d['text']), place=d.get('place'))


class SchedulerError(ValueError):
    pass


class Scheduler:
    def __init__(self, clock: Callable[[], datetime] = now_kst, store=None) -> None:
        """store: load()/save() 를 가진 JsonStore. None이면 리마인더를 저장하지 않는다."""
        self._clock = clock
        self._store = store
        self._lock = threading.Lock()
        self._alarms: List[Alarm] = []
        self.missed: List[Alarm] = []
        if store is not None:
            now = clock()
            for d in store.load():
                try:
                    a = Alarm.from_json(d)
                except (KeyError, ValueError, TypeError):
                    continue
                (self.missed if a.due <= now else self._alarms).append(a)
            if self.missed:
                self._save()
        self._next_id = max((a.id for a in self._alarms + self.missed), default=0) + 1

    # ---------------------------------------------------------------- 내부
    def _new_id(self) -> int:
        i = self._next_id
        self._next_id += 1
        return i

    def _save(self) -> None:
        if self._store is not None:
            self._store.save([a.to_json() for a in self._alarms if a.kind == 'reminder'])

    # ---------------------------------------------------------------- 타이머
    def add_timer(self, minutes: int, label: str = '타이머') -> Alarm:
        if not isinstance(minutes, int) or not 1 <= minutes <= 180:
            raise SchedulerError('타이머는 1분에서 180분까지만 맞출 수 있음')
        with self._lock:
            if sum(a.kind == 'timer' for a in self._alarms) >= MAX_TIMERS:
                raise SchedulerError(f'타이머는 동시에 {MAX_TIMERS}개까지만 가능')
            alarm = Alarm(self._new_id(), 'timer', self._clock() + timedelta(minutes=minutes),
                          (label or '타이머').strip()[:20], minutes=minutes)
            self._alarms.append(alarm)
        return alarm

    # ---------------------------------------------------------------- 리마인더
    def add_reminder(self, due: datetime, text: str, place: Optional[str] = None) -> Alarm:
        text = (text or '').strip()
        if not text:
            raise SchedulerError('알릴 내용이 비어 있음')
        if len(text) > 100:
            raise SchedulerError('알릴 내용은 100자까지')
        if due.tzinfo is None:
            due = due.replace(tzinfo=KST)
        now = self._clock()
        if due <= now:
            raise SchedulerError(f'이미 지난 시각 ({spoken_time(due)}). 지금은 {spoken_time(now)}')
        if due > now + timedelta(days=30):
            raise SchedulerError('리마인더는 30일 이내만 가능')
        with self._lock:
            if sum(a.kind == 'reminder' for a in self._alarms) >= MAX_REMINDERS:
                raise SchedulerError(f'리마인더는 {MAX_REMINDERS}개까지만 가능')
            alarm = Alarm(self._new_id(), 'reminder', due, text, place=place)
            self._alarms.append(alarm)
            self._save()
        return alarm

    # ---------------------------------------------------------------- 공통
    def list(self, kind: Optional[str] = None) -> List[Alarm]:
        with self._lock:
            items = [a for a in self._alarms if kind is None or a.kind == kind]
        return sorted(items, key=lambda a: a.due)

    def cancel(self, alarm_id: int, kind: Optional[str] = None) -> bool:
        with self._lock:
            before = len(self._alarms)
            self._alarms = [a for a in self._alarms
                            if not (a.id == alarm_id and (kind is None or a.kind == kind))]
            changed = len(self._alarms) != before
            if changed:
                self._save()
            return changed

    def pop_due(self) -> List[Alarm]:
        """시각이 된 알림을 꺼내서 돌려준다. 1초 타이머에서 부른다."""
        now = self._clock()
        with self._lock:
            due = [a for a in self._alarms if a.due <= now]
            if not due:
                return []
            self._alarms = [a for a in self._alarms if a.due > now]
            if any(a.kind == 'reminder' for a in due):
                self._save()
        return sorted(due, key=lambda a: a.due)

    def take_missed(self) -> List[Alarm]:
        missed, self.missed = self.missed, []
        return missed


def parse_when(value: str, now: datetime) -> datetime:
    """'15:00', '2026-12-20 09:00', ISO 8601 을 한국 표준시 datetime 으로 바꾼다.

    시각만 주면 오늘 날짜로 본다. 이미 지났으면 SchedulerError (05 6장).
    """
    s = str(value or '').strip()
    if not s:
        raise SchedulerError('시각이 비어 있음')
    try:
        if len(s) <= 5 and ':' in s:
            h, m = s.split(':')
            t = now.replace(hour=int(h), minute=int(m), second=0, microsecond=0)
        else:
            t = datetime.fromisoformat(s.replace(' ', 'T'))
    except ValueError as e:
        raise SchedulerError(f'시각 형식을 알 수 없음: {s} (HH:MM 또는 YYYY-MM-DD HH:MM)') from e
    if t.tzinfo is None:
        t = t.replace(tzinfo=KST)
    return t


def alarm_sentence(alarm: Alarm) -> str:
    """알림 때 말할 문장 (05 5.7, 06 2.4)."""
    if alarm.kind == 'timer':
        name = '' if alarm.text == '타이머' else f'{alarm.text} '
        return f'{name}{alarm.minutes}분 지났어요.'
    return f'{spoken_time(alarm.due)}예요. {alarm.text} 시간이에요.'


def missed_sentence(missed: List[Alarm], today=None) -> str:
    """놓친 알림 안내 (06 VR-13). 오늘이 아닌 알림은 날짜를 붙인다."""
    if not missed:
        return ''
    today = today or now_kst().date()

    def when(a: Alarm) -> str:
        t = spoken_time(a.due)
        return t if a.due.date() == today else f'{a.due.month}월 {a.due.day}일 {t}'
    items = [f'{when(a)} {a.text}' for a in missed[:3]]
    more = f' 외 {len(missed) - 3}개' if len(missed) > 3 else ''
    return f'놓친 알림이 있어요. {", ".join(items)}{more}.'
