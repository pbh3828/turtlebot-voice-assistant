from datetime import datetime, timedelta

import pytest

from tva_agent.places import load_place_names
from tva_agent.scheduler import (Scheduler, SchedulerError, alarm_sentence, missed_sentence,
                                 parse_when)
from tva_agent.stores import JsonStore, Stores
from tva_agent.timeutil import KST
from tva_agent.tools import reminder_tools, time_tools
from tva_agent.tools.context import ToolContext
from tva_agent.tools.registry import ToolRegistry

PLACES = ['책상 자리', '침대 자리']


class FakeClock:
    def __init__(self):
        self.t = datetime(2026, 12, 19, 14, 10, tzinfo=KST)

    def __call__(self):
        return self.t


@pytest.fixture
def setup(tmp_path):
    clock = FakeClock()
    stores = Stores(tmp_path)
    sched = Scheduler(clock=clock, store=stores.reminders)
    ctx = ToolContext(stores=stores, scheduler=sched, clock=clock)
    reg = ToolRegistry()
    time_tools.register(reg, ctx)
    reminder_tools.register(reg, ctx, PLACES)
    return reg, sched, clock, stores


def test_parse_when():
    now = datetime(2026, 12, 19, 14, 10, tzinfo=KST)
    assert parse_when('15:00', now) == datetime(2026, 12, 19, 15, 0, tzinfo=KST)
    assert parse_when('2026-12-20 09:00', now) == datetime(2026, 12, 20, 9, 0, tzinfo=KST)
    assert parse_when('2026-12-20T09:30:00+09:00', now).hour == 9
    with pytest.raises(SchedulerError):
        parse_when('세시', now)


def test_set_list_cancel(setup):
    reg, sched, clock, _ = setup
    out = reg.execute('set_reminder', {'time': '15:00', 'text': '온라인 회의'})
    assert out == '리마인더 1번 설정: 오후 3시 "온라인 회의" 알림'
    out = reg.execute('set_reminder', {'time': '2026-12-20 09:00', 'text': '약 먹기', 'place': '책상 자리'})
    assert '12월 20일' in out and '오전 9시' in out and '책상 자리' in out
    assert reg.execute('list_reminders', {}) == '1번 오후 3시 온라인 회의 / 2번 12월 20일 오전 9시 약 먹기'
    assert reg.execute('cancel_reminder', {'id': 1}) == '1번 리마인더 취소'
    assert reg.execute('cancel_reminder', {'id': 1}).startswith('실패')


def test_reject_bad_input(setup):
    reg, *_ = setup
    assert '이미 지난 시각' in reg.execute('set_reminder', {'time': '13:00', 'text': '점심'})
    assert reg.execute('set_reminder', {'time': '15:00', 'text': ' '}).startswith('실패')
    assert reg.execute('set_reminder', {'time': '2027-02-01 09:00', 'text': 'x'}).startswith('실패')
    assert reg.execute('set_reminder', {'time': '15:00', 'text': 'x', 'place': '부엌'}).startswith('실패')


def test_fire_and_sentence(setup):
    reg, sched, clock, stores = setup
    reg.execute('set_reminder', {'time': '15:00', 'text': '온라인 회의'})
    clock.t += timedelta(minutes=49)
    assert sched.pop_due() == []
    clock.t += timedelta(minutes=1)
    fired = sched.pop_due()
    assert [alarm_sentence(a) for a in fired] == ['오후 3시예요. 온라인 회의 시간이에요.']
    assert stores.reminders.load() == []  # 울린 것은 파일에서도 지움


def test_persist_and_missed(tmp_path):
    clock = FakeClock()
    store = JsonStore(tmp_path / 'reminders.json', [])
    s1 = Scheduler(clock=clock, store=store)
    s1.add_reminder(datetime(2026, 12, 19, 15, 0, tzinfo=KST), '회의')
    s1.add_reminder(datetime(2026, 12, 19, 18, 0, tzinfo=KST), '저녁')
    s1.add_timer(5)  # 타이머는 저장하지 않음
    assert len(store.load()) == 2

    clock.t = datetime(2026, 12, 19, 16, 0, tzinfo=KST)  # 꺼져 있는 동안 3시가 지남
    s2 = Scheduler(clock=clock, store=store)
    assert [a.text for a in s2.list('reminder')] == ['저녁']
    assert s2.list('timer') == []
    missed = s2.take_missed()
    assert missed_sentence(missed, clock.t.date()) == '놓친 알림이 있어요. 오후 3시 회의.'
    assert missed_sentence(missed, clock.t.date() + timedelta(days=1)) == '놓친 알림이 있어요. 12월 19일 오후 3시 회의.'
    assert s2.take_missed() == []
    assert [d['text'] for d in store.load()] == ['저녁']
    # 새 번호는 이전 번호와 겹치지 않음
    assert s2.add_reminder(datetime(2026, 12, 19, 20, 0, tzinfo=KST), '운동').id == 3


def test_broken_file_is_ignored(tmp_path):
    p = tmp_path / 'reminders.json'
    p.write_text('[{"id": 1}, {"id": 2, "time": "2026-12-19T15:00:00+09:00", "text": "회의"}]',
                 encoding='utf-8')
    s = Scheduler(clock=FakeClock(), store=JsonStore(p, []))
    assert [a.text for a in s.list()] == ['회의']


def test_timer_cancel_does_not_touch_reminder(setup):
    reg, sched, *_ = setup
    reg.execute('set_reminder', {'time': '15:00', 'text': '회의'})
    assert reg.execute('cancel_timer', {'id': 1}).startswith('실패')
    assert len(sched.list('reminder')) == 1


def test_load_place_names(tmp_path):
    p = tmp_path / 'places.yaml'
    p.write_text('places:\n  책상 자리: {x: 0}\n  침대 자리: {x: 1}\n', encoding='utf-8')
    assert load_place_names(str(p)) == PLACES
    assert load_place_names(str(tmp_path / 'none.yaml')) == []
