"""타이머·리마인더 스케줄러 (05 5.7).

5.2 단계: 타이머만 구현. 리마인더 저장·복원, 60초 전 출발은 5.3 단계에서 추가한다.
"""
import itertools
import threading
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Callable, List, Literal, Optional

from .timeutil import now_kst

MAX_TIMERS = 5


@dataclass
class Alarm:
    id: int
    kind: Literal['timer', 'reminder']
    due: datetime
    text: str
    minutes: int = 0
    place: Optional[str] = None
    departed: bool = False


class SchedulerError(ValueError):
    pass


class Scheduler:
    def __init__(self, clock: Callable[[], datetime] = now_kst) -> None:
        self._clock = clock
        self._alarms: List[Alarm] = []
        self._ids = itertools.count(1)
        self._lock = threading.Lock()

    def add_timer(self, minutes: int, label: str = '타이머') -> Alarm:
        if not isinstance(minutes, int) or not 1 <= minutes <= 180:
            raise SchedulerError('타이머는 1분에서 180분까지만 맞출 수 있음')
        with self._lock:
            if sum(a.kind == 'timer' for a in self._alarms) >= MAX_TIMERS:
                raise SchedulerError(f'타이머는 동시에 {MAX_TIMERS}개까지만 가능')
            alarm = Alarm(next(self._ids), 'timer', self._clock() + timedelta(minutes=minutes),
                          (label or '타이머').strip()[:20], minutes=minutes)
            self._alarms.append(alarm)
        return alarm

    def list(self) -> List[Alarm]:
        with self._lock:
            return sorted(self._alarms, key=lambda a: a.due)

    def cancel(self, alarm_id: int) -> bool:
        with self._lock:
            before = len(self._alarms)
            self._alarms = [a for a in self._alarms if a.id != alarm_id]
            return len(self._alarms) != before

    def pop_due(self) -> List[Alarm]:
        """시각이 된 알림을 꺼내서 돌려준다. 1초 타이머에서 부른다."""
        now = self._clock()
        with self._lock:
            due = [a for a in self._alarms if a.due <= now]
            self._alarms = [a for a in self._alarms if a.due > now]
        return sorted(due, key=lambda a: a.due)


def alarm_sentence(alarm: Alarm) -> str:
    """알림 때 말할 문장 (05 5.7, 06 2.4)."""
    if alarm.kind == 'timer':
        name = '' if alarm.text == '타이머' else f'{alarm.text} '
        return f'{name}{alarm.minutes}분 지났어요.'
    return f'{alarm.text} 시간이에요.'
