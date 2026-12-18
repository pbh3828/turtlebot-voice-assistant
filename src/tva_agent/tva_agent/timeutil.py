"""한국 표준시와 말하기 좋은 시각 표현 (06 2.1)."""
from datetime import datetime
from zoneinfo import ZoneInfo

KST = ZoneInfo('Asia/Seoul')
WEEKDAYS = ['월요일', '화요일', '수요일', '목요일', '금요일', '토요일', '일요일']


def now_kst() -> datetime:
    return datetime.now(KST)


def spoken_time(t: datetime) -> str:
    """'오후 3시', '오전 9시 5분'처럼 말하기 좋은 시각."""
    ampm = '오전' if t.hour < 12 else '오후'
    h = t.hour % 12 or 12
    return f'{ampm} {h}시' if t.minute == 0 else f'{ampm} {h}시 {t.minute}분'


def spoken_date(t: datetime) -> str:
    return f'{t.year}년 {t.month}월 {t.day}일 {WEEKDAYS[t.weekday()]}'
