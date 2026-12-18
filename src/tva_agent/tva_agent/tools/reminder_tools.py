"""Claude 도구: set_reminder, list_reminders, cancel_reminder (05 6장, 07 7장)."""
from ..scheduler import SchedulerError, parse_when
from ..timeutil import spoken_date, spoken_time
from .context import ToolContext
from .registry import Tool, ToolRegistry


def register(registry: ToolRegistry, ctx: ToolContext, places=None) -> None:
    places = list(places or [])

    def set_reminder(args: dict) -> str:
        place = args.get('place') or None
        if place and places and place not in places:
            return f'실패: 등록되지 않은 장소. 가능한 장소: {", ".join(places)}'
        try:
            due = parse_when(args.get('time'), ctx.clock())
            alarm = ctx.scheduler.add_reminder(due, args.get('text'), place)
        except SchedulerError as e:
            return f'실패: {e}'
        when = spoken_time(alarm.due)
        if alarm.due.date() != ctx.clock().date():
            when = f'{spoken_date(alarm.due)} {when}'
        where = f' {place}에서' if place else ''
        return f'리마인더 {alarm.id}번 설정: {when}{where} "{alarm.text}" 알림'

    def list_reminders(_args: dict) -> str:
        items = ctx.scheduler.list('reminder')
        if not items:
            return '리마인더 없음'
        today = ctx.clock().date()

        def when(a):
            t = spoken_time(a.due)
            return t if a.due.date() == today else f'{a.due.month}월 {a.due.day}일 {t}'
        return ' / '.join(f'{a.id}번 {when(a)} {a.text}' for a in items)

    def cancel_reminder(args: dict) -> str:
        try:
            rid = int(args.get('id'))
        except (TypeError, ValueError):
            return '실패: 취소할 리마인더 번호가 필요함'
        if ctx.scheduler.cancel(rid, kind='reminder'):
            return f'{rid}번 리마인더 취소'
        return f'실패: {rid}번 리마인더 없음'

    place_schema = {'type': 'string', 'description': '알릴 장소 (선택). 이동 기능이 생기면 그 장소로 가서 알린다'}
    if places:
        place_schema['enum'] = places
    registry.register(Tool(
        'set_reminder',
        '정한 시각에 알림을 말한다. 오늘이면 time에 "HH:MM"(24시간), 다른 날이면 "YYYY-MM-DD HH:MM". '
        '"내일", "모레"는 시스템 프롬프트의 오늘 날짜로 계산한다. 30일 이내만 가능.',
        {'type': 'object',
         'properties': {'time': {'type': 'string', 'description': '알림 시각'},
                        'text': {'type': 'string', 'description': '알릴 내용 (예: 온라인 회의, 약 먹기)'},
                        'place': place_schema},
         'required': ['time', 'text']},
        set_reminder))
    registry.register(Tool('list_reminders', '남아 있는 리마인더를 번호, 시각, 내용과 함께 알려준다.',
                           {'type': 'object', 'properties': {}}, list_reminders))
    registry.register(Tool(
        'cancel_reminder', '번호로 리마인더를 취소한다. 번호를 모르면 먼저 list_reminders를 쓴다.',
        {'type': 'object', 'properties': {'id': {'type': 'integer'}}, 'required': ['id']},
        cancel_reminder))
