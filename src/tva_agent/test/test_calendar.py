import json
import threading
import urllib.request
from datetime import datetime

import pytest

from tva_agent.events import EventError, EventStore, notify_sentence
from tva_agent.monitor_node import serve
from tva_agent.stores import Stores
from tva_agent.scheduler import Scheduler
from tva_agent.timeutil import KST
from tva_agent.tools import calendar_tools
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
    store = EventStore(tmp_path / 'events.json')
    ctx = ToolContext(stores=Stores(tmp_path), scheduler=Scheduler(clock=clock), clock=clock)
    reg = ToolRegistry()
    calendar_tools.register(reg, ctx, store)
    return reg, store, clock


def test_store_validation(tmp_path):
    s = EventStore(tmp_path / 'e.json')
    e = s.add({'date': '2026-12-20', 'time': '9:05', 'title': ' 치과 '})
    assert e == {'date': '2026-12-20', 'time': '09:05', 'title': '치과', 'notify': 10, 'memo': '', 'id': 1}
    for bad in [{'date': '2026-13-01', 'title': 'x'}, {'date': '2026-12-20', 'title': ''},
                {'date': '2026-12-20', 'time': '25:00', 'title': 'x'}, {'date': '12/20', 'title': 'x'},
                {'date': '2026-12-20', 'title': 'x', 'notify': -1}]:
        with pytest.raises(EventError):
            s.add(bad)
    assert s.add({'date': '2026-12-20', 'time': '', 'title': '생일'})['time'] is None


def test_store_update_delete_sorted(tmp_path):
    s = EventStore(tmp_path / 'e.json')
    s.add({'date': '2026-12-21', 'time': '10:00', 'title': 'b'})
    s.add({'date': '2026-12-20', 'time': '15:00', 'title': 'a'})
    s.add({'date': '2026-12-20', 'time': None, 'title': '종일'})
    assert [e['title'] for e in s.all()] == ['종일', 'a', 'b']
    assert s.update(1, {'time': '08:30'})['time'] == '08:30'
    assert s.update(1, {'time': None})['time'] is None
    with pytest.raises(EventError):
        s.update(99, {'title': 'x'})
    s.delete(2)
    assert [e['id'] for e in s.all()] == [3, 1]
    assert s.add({'date': '2026-12-22', 'title': 'c'})['id'] == 4


def test_tools(setup):
    reg, store, _ = setup
    assert reg.execute('list_events', {}) == '12월 19일 토요일: 일정 없음'
    out = reg.execute('add_event', {'date': '2026-12-19', 'time': '15:00', 'title': '치과'})
    assert out == '일정 추가: 12월 19일 토요일 1번 오후 3시 치과, 10분 전 알림'
    reg.execute('add_event', {'date': '2026-12-20', 'title': '엄마 생신'})
    assert reg.execute('list_events', {}) == '12월 19일 토요일 일정 1개: 12월 19일 토요일: 1번 오후 3시 치과'
    week = reg.execute('list_events', {'from_date': '2026-12-19', 'to_date': '2026-12-25'})
    assert '2개' in week and '2번 종일 엄마 생신' in week
    assert reg.execute('update_event', {'id': 1, 'time': '16:30'}).endswith('오후 4시 30분 치과')
    assert reg.execute('delete_event', {'id': 2}).startswith('일정 삭제')
    assert reg.execute('delete_event', {'id': 2}).startswith('실패')
    assert reg.execute('add_event', {'date': '내일', 'title': 'x'}).startswith('실패')
    assert reg.execute('list_events', {'from_date': '2026-01-01', 'to_date': '2026-12-31'}).startswith('실패')


def test_notifications(tmp_path):
    s = EventStore(tmp_path / 'e.json')
    s.add({'date': '2026-12-19', 'time': '15:00', 'title': '회의'})
    s.add({'date': '2026-12-19', 'time': '15:00', 'title': '조용', 'notify': 0})
    s.add({'date': '2026-12-19', 'title': '종일'})
    done = set()
    assert s.due_notifications(datetime(2026, 12, 19, 14, 49, tzinfo=KST), done) == []
    now = datetime(2026, 12, 19, 14, 50, tzinfo=KST)
    due = s.due_notifications(now, done)
    assert [e['title'] for e in due] == ['회의']
    assert notify_sentence(due[0], now) == '10분 뒤 회의 일정이 있어요.'
    assert s.due_notifications(datetime(2026, 12, 19, 14, 55, tzinfo=KST), done) == []
    s.update(1, {'time': '16:00', 'notify': 60})        # 시각을 바꾸면 다시 알림
    later = datetime(2026, 12, 19, 15, 0, tzinfo=KST)
    assert notify_sentence(s.due_notifications(later, done)[0], later) == '1시간 뒤 회의 일정이 있어요.'


def test_web_api(tmp_path):
    store = EventStore(tmp_path / 'e.json')
    httpd = serve(0, store, log=lambda *_: None)
    base = f'http://127.0.0.1:{httpd.server_address[1]}'

    def call(method, path, body=None):
        req = urllib.request.Request(base + path, method=method,
                                     data=json.dumps(body).encode() if body is not None else None,
                                     headers={'Content-Type': 'application/json'})
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, r.read().decode()
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode()
    try:
        code, html = call('GET', '/')
        assert code == 200 and '터틀 캘린더' in html
        code, body = call('POST', '/api/events', {'title': '치과', 'date': '2026-12-20', 'time': '15:00', 'notify': 30})
        assert code == 201 and json.loads(body)['id'] == 1
        assert call('POST', '/api/events', {'title': '', 'date': '2026-12-20'})[0] == 400
        code, body = call('GET', '/api/events?from=2026-12-01&to=2026-12-31')
        assert [e['title'] for e in json.loads(body)['events']] == ['치과']
        assert json.loads(call('PUT', '/api/events/1', {'title': '치과 검진'})[1])['title'] == '치과 검진'
        assert call('DELETE', '/api/events/1')[0] == 200
        assert call('DELETE', '/api/events/1')[0] == 404
        assert call('GET', '/nope')[0] == 404
    finally:
        httpd.shutdown()


def test_concurrent_adds(tmp_path):
    s1, s2 = EventStore(tmp_path / 'e.json'), EventStore(tmp_path / 'e.json')
    ts = [threading.Thread(target=lambda s=s: [s.add({'date': '2026-12-20', 'title': 't'}) for _ in range(20)])
          for s in (s1, s2)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    ids = [e['id'] for e in s1.all()]
    assert sorted(ids) == list(range(1, 41))
