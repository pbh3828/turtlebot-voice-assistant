"""Claude 도구: get_time, set_timer, list_timers, cancel_timer (05 6장, 07 7장)."""
from ..scheduler import SchedulerError
from ..timeutil import spoken_date, spoken_time
from .context import ToolContext
from .registry import Tool, ToolRegistry

NO_INPUT = {'type': 'object', 'properties': {}}


def register(registry: ToolRegistry, ctx: ToolContext) -> None:
    def get_time(_args: dict) -> str:
        now = ctx.clock()
        return f'{spoken_date(now)} {spoken_time(now)}'

    def set_timer(args: dict) -> str:
        try:
            minutes = int(args.get('minutes'))
        except (TypeError, ValueError):
            return '실패: 분을 숫자로 알려줘야 함'
        try:
            alarm = ctx.scheduler.add_timer(minutes, args.get('label') or '타이머')
        except SchedulerError as e:
            return f'실패: {e}'
        return f'{minutes}분 타이머 설정, {spoken_time(alarm.due)}에 끝남 (번호 {alarm.id})'

    def list_timers(_args: dict) -> str:
        timers = [a for a in ctx.scheduler.list() if a.kind == 'timer']
        if not timers:
            return '타이머 없음'
        return ' / '.join(f'{a.id}번 {a.text} {spoken_time(a.due)}에 끝남' for a in timers)

    def cancel_timer(args: dict) -> str:
        try:
            alarm_id = int(args.get('id'))
        except (TypeError, ValueError):
            return '실패: 취소할 타이머 번호가 필요함'
        return f'{alarm_id}번 타이머 취소' if ctx.scheduler.cancel(alarm_id) else f'실패: {alarm_id}번 타이머 없음'

    registry.register(Tool('get_time', '현재 날짜, 요일, 시각을 한국 표준시로 알려준다.', NO_INPUT, get_time))
    registry.register(Tool(
        'set_timer', '정한 분 뒤에 알려주는 타이머를 맞춘다. 1~180분, 동시에 최대 5개.',
        {'type': 'object',
         'properties': {'minutes': {'type': 'integer', 'minimum': 1, 'maximum': 180, 'description': '분'},
                        'label': {'type': 'string', 'description': '타이머 이름 (선택, 예: 공부, 라면)'}},
         'required': ['minutes']},
        set_timer))
    registry.register(Tool('list_timers', '남아 있는 타이머 목록과 끝나는 시각.', NO_INPUT, list_timers))
    registry.register(Tool(
        'cancel_timer', '번호로 타이머를 취소한다. 번호를 모르면 먼저 list_timers를 쓴다.',
        {'type': 'object', 'properties': {'id': {'type': 'integer'}}, 'required': ['id']},
        cancel_timer))
