"""Claude 도구: list_events, add_event, update_event, delete_event (자체 캘린더).

일정은 웹 캘린더(monitor_node, http://PC주소:8080)와 같은 파일을 쓴다.
"""
from datetime import date, timedelta

from ..events import EventError, EventStore
from ..timeutil import spoken_time
from .context import ToolContext
from .registry import Tool, ToolRegistry

WEEKDAYS = '월화수목금토일'


def spoken_day(d: str) -> str:
    x = date.fromisoformat(d)
    return f'{x.month}월 {x.day}일 {WEEKDAYS[x.weekday()]}요일'


def spoken_event(e: dict) -> str:
    if e.get('time'):
        h, m = map(int, e['time'].split(':'))
        from datetime import datetime
        when = spoken_time(datetime(2000, 1, 1, h, m))
    else:
        when = '종일'
    return f'{e["id"]}번 {when} {e["title"]}'


def register(registry: ToolRegistry, ctx: ToolContext, store: EventStore = None) -> None:
    store = store or EventStore()

    def today() -> date:
        return ctx.clock().date()

    def list_events(args: dict) -> str:
        try:
            start = args.get('from_date') or today().isoformat()
            end = args.get('to_date') or start
            if date.fromisoformat(end) < date.fromisoformat(start):
                start, end = end, start
            if (date.fromisoformat(end) - date.fromisoformat(start)).days > 31:
                return '실패: 한 번에 31일까지만 조회 가능'
            events = store.between(start, end)
        except (EventError, ValueError) as e:
            return f'실패: {e}'
        span = spoken_day(start) if start == end else f'{spoken_day(start)}~{spoken_day(end)}'
        if not events:
            return f'{span}: 일정 없음'
        days = {}
        for e in events:
            days.setdefault(e['date'], []).append(spoken_event(e))
        return f'{span} 일정 {len(events)}개: ' + ' | '.join(
            f'{spoken_day(d)}: ' + ', '.join(items) for d, items in days.items())

    def add_event(args: dict) -> str:
        data = {'date': args.get('date'), 'time': args.get('time'), 'title': args.get('title'),
                'notify': args.get('notify_minutes', 10), 'memo': args.get('memo', '')}
        try:
            e = store.add(data)
        except EventError as err:
            return f'실패: {err}'
        alarm = f', {e["notify"]}분 전 알림' if e.get('time') and e['notify'] else ''
        return f'일정 추가: {spoken_day(e["date"])} {spoken_event(e)}{alarm}'

    def update_event(args: dict) -> str:
        try:
            event_id = int(args.get('id'))
        except (TypeError, ValueError):
            return '실패: 고칠 일정 번호가 필요함'
        data = {k: args[k] for k in ('date', 'time', 'title', 'memo') if k in args}
        if 'notify_minutes' in args:
            data['notify'] = args['notify_minutes']
        if args.get('all_day'):
            data['time'] = None
        if not data:
            return '실패: 바꿀 내용이 없음'
        try:
            e = store.update(event_id, data)
        except EventError as err:
            return f'실패: {err}'
        return f'일정 수정: {spoken_day(e["date"])} {spoken_event(e)}'

    def delete_event(args: dict) -> str:
        try:
            e = store.delete(int(args.get('id')))
        except (TypeError, ValueError):
            return '실패: 지울 일정 번호가 필요함'
        except EventError as err:
            return f'실패: {err}'
        return f'일정 삭제: {spoken_day(e["date"])} {spoken_event(e)}'

    date_desc = 'YYYY-MM-DD. "내일", "다음 주 월요일"은 시스템 프롬프트의 오늘 날짜로 계산한다'
    registry.register(Tool(
        'list_events', '캘린더 일정을 조회한다. 날짜를 안 주면 오늘. 이번 주처럼 기간이면 from_date~to_date.',
        {'type': 'object', 'properties': {'from_date': {'type': 'string', 'description': date_desc},
                                          'to_date': {'type': 'string', 'description': date_desc}}},
        list_events))
    registry.register(Tool(
        'add_event', '캘린더에 일정을 추가한다. 시각이 없으면 종일 일정. 시각이 있으면 기본 10분 전에 로봇이 말로 알린다.',
        {'type': 'object',
         'properties': {'date': {'type': 'string', 'description': date_desc},
                        'time': {'type': 'string', 'description': 'HH:MM 24시간. 종일이면 비움'},
                        'title': {'type': 'string', 'description': '일정 이름 (예: 치과, 팀 회의)'},
                        'notify_minutes': {'type': 'integer', 'description': '몇 분 전에 알릴지. 0이면 알림 없음'},
                        'memo': {'type': 'string'}},
         'required': ['date', 'title']},
        add_event))
    registry.register(Tool(
        'update_event', '일정 번호로 날짜·시각·이름·알림을 바꾼다. 번호를 모르면 먼저 list_events를 쓴다.',
        {'type': 'object',
         'properties': {'id': {'type': 'integer'}, 'date': {'type': 'string'}, 'time': {'type': 'string'},
                        'all_day': {'type': 'boolean'}, 'title': {'type': 'string'},
                        'notify_minutes': {'type': 'integer'}, 'memo': {'type': 'string'}},
         'required': ['id']},
        update_event))
    registry.register(Tool(
        'delete_event', '일정 번호로 일정을 지운다. 번호를 모르면 먼저 list_events를 쓴다.',
        {'type': 'object', 'properties': {'id': {'type': 'integer'}}, 'required': ['id']},
        delete_event))
