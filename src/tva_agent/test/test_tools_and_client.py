import threading
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

from tva_agent.claude_client import TOO_LONG, ClaudeClient, ClaudeUnavailable
from tva_agent.env import load_env
from tva_agent.scheduler import Scheduler, SchedulerError, alarm_sentence
from tva_agent.stores import Stores
from tva_agent.timeutil import KST, spoken_time
from tva_agent.tools import memo_tools, time_tools
from tva_agent.tools.context import ToolContext
from tva_agent.tools.registry import ToolRegistry


class FakeClock:
    def __init__(self):
        self.t = datetime(2026, 12, 19, 14, 10, tzinfo=KST)

    def __call__(self):
        return self.t


@pytest.fixture
def setup(tmp_path):
    clock = FakeClock()
    sched = Scheduler(clock=clock)
    ctx = ToolContext(stores=Stores(tmp_path), scheduler=sched, clock=clock)
    reg = ToolRegistry()
    time_tools.register(reg, ctx)
    memo_tools.register(reg, ctx)
    return reg, sched, clock


# ---------------------------------------------------------------- 시각 표현
def test_spoken_time():
    assert spoken_time(datetime(2026, 1, 1, 15, 0)) == '오후 3시'
    assert spoken_time(datetime(2026, 1, 1, 9, 5)) == '오전 9시 5분'
    assert spoken_time(datetime(2026, 1, 1, 0, 30)) == '오전 12시 30분'
    assert spoken_time(datetime(2026, 1, 1, 12, 0)) == '오후 12시'


# ---------------------------------------------------------------- 도구
def test_get_time(setup):
    reg, _, _ = setup
    assert reg.execute('get_time', {}) == '2026년 12월 19일 토요일 오후 2시 10분'


def test_timer_set_and_fire(setup):
    reg, sched, clock = setup
    out = reg.execute('set_timer', {'minutes': 25, 'label': '공부'})
    assert '오후 2시 35분' in out
    assert sched.pop_due() == []
    clock.t += timedelta(minutes=25)
    due = sched.pop_due()
    assert len(due) == 1 and alarm_sentence(due[0]) == '공부 25분 지났어요.'
    assert sched.list() == []


def test_timer_limits(setup):
    reg, _, _ = setup
    assert reg.execute('set_timer', {'minutes': 0}).startswith('실패')
    assert reg.execute('set_timer', {'minutes': 181}).startswith('실패')
    assert reg.execute('set_timer', {'minutes': 'abc'}).startswith('실패')
    for _ in range(5):
        assert not reg.execute('set_timer', {'minutes': 5}).startswith('실패')
    assert reg.execute('set_timer', {'minutes': 5}).startswith('실패')


def test_timer_list_cancel(setup):
    reg, _, _ = setup
    assert reg.execute('list_timers', {}) == '타이머 없음'
    reg.execute('set_timer', {'minutes': 3})
    assert '1번' in reg.execute('list_timers', {})
    assert reg.execute('cancel_timer', {'id': 1}) == '1번 타이머 취소'
    assert reg.execute('cancel_timer', {'id': 1}).startswith('실패')


def test_default_timer_sentence():
    s = Scheduler()
    a = s.add_timer(10)
    assert alarm_sentence(a) == '10분 지났어요.'
    with pytest.raises(SchedulerError):
        s.add_timer(0)


def test_memos(setup):
    reg, _, _ = setup
    assert reg.execute('read_memos', {}) == '메모 없음'
    assert reg.execute('add_memo', {'text': '우유 사기'}) == '메모 1번 저장: 우유 사기'
    reg.execute('add_memo', {'text': '택배 받기'})
    assert reg.execute('read_memos', {}) == '메모 2개: 1번 우유 사기 / 2번 택배 받기'
    assert reg.execute('delete_memo', {'id': 1}) == '1번 메모 삭제'
    assert reg.execute('add_memo', {'text': '책 반납'}) == '메모 3번 저장: 책 반납'  # 번호 재사용 안 함
    assert reg.execute('delete_memo', {'id': 9}).startswith('실패')
    assert reg.execute('add_memo', {'text': '  '}).startswith('실패')


# ---------------------------------------------------------------- env
def test_load_env(tmp_path, monkeypatch):
    monkeypatch.delenv('TVA_TEST_KEY', raising=False)
    f = tmp_path / '.env'
    f.write_text('# 주석\nTVA_TEST_KEY="abc"\nEMPTY=\n')
    assert load_env(f) == ['TVA_TEST_KEY']
    import os
    assert os.environ['TVA_TEST_KEY'] == 'abc'
    assert load_env(tmp_path / 'none') == []


# ---------------------------------------------------------------- ClaudeClient (가짜 API)
def block(**kw):
    return SimpleNamespace(**kw)


class FakeMessages:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def create(self, **kw):
        self.calls.append(kw)
        r = self.responses.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


def fake_client(responses):
    return SimpleNamespace(messages=FakeMessages(responses))


def test_client_tool_loop(setup):
    reg, _, _ = setup
    api = fake_client([
        block(stop_reason='tool_use', content=[
            block(type='text', text='확인해 볼게요.'),
            block(type='tool_use', id='t1', name='get_time', input={})]),
        block(stop_reason='end_turn', content=[block(type='text', text='오후 2시 10분이에요.')]),
    ])
    spoken = []
    c = ClaudeClient('m', lambda: 'sys', client=api)
    assert c.run('지금 몇 시야?', reg, on_speak=spoken.append) == '오후 2시 10분이에요.'
    assert spoken == ['확인해 볼게요.']
    second = api.messages.calls[1]['messages']
    assert second[2]['content'][0]['content'] == '2026년 12월 19일 토요일 오후 2시 10분'
    assert c.history[0] == {'role': 'user', 'content': '지금 몇 시야?'}
    remembered = c.history[1]['content']
    assert remembered.startswith('오후 2시 10분이에요.')
    assert '[실행한 도구: get_time() -> 2026년 12월 19일 토요일 오후 2시 10분]' in remembered


def test_client_max_rounds(setup):
    reg, _, _ = setup
    loop = block(stop_reason='tool_use', content=[block(type='tool_use', id='t', name='get_time', input={})])
    c = ClaudeClient('m', lambda: 's', max_rounds=3, client=fake_client([loop] * 3))
    assert c.run('x', reg) == TOO_LONG


def test_client_unavailable(setup):
    reg, _, _ = setup
    c = ClaudeClient('m', lambda: 's', client=fake_client([RuntimeError('network')]))
    with pytest.raises(ClaudeUnavailable):
        c.run('x', reg)


def test_client_cancel(setup):
    reg, _, _ = setup
    ev = threading.Event()
    ev.set()
    c = ClaudeClient('m', lambda: 's', client=fake_client([]))
    assert c.run('x', reg, cancel=ev) == ''


def test_history_trim(setup):
    reg, _, _ = setup
    done = block(stop_reason='end_turn', content=[block(type='text', text='네')])
    c = ClaudeClient('m', lambda: 's', history_turns=2, client=fake_client([done] * 5))
    for i in range(5):
        c.run(f'q{i}', reg)
    assert [h['content'] for h in c.history] == ['q3', '네', 'q4', '네']
