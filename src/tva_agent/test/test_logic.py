from tva_agent.battery import BatteryMonitor
from tva_agent.state import AgentState, StateHolder
from tva_agent.stores import JsonStore
from tva_agent.tools.registry import Tool, ToolRegistry


def test_battery_first_repeat_recover():
    b = BatteryMonitor(low_v=11.0, hold=30, repeat=300)
    assert b.update(10.9, 0) == 'NONE'
    assert b.update(10.9, 31) == 'LOW_FIRST'
    assert b.update(10.9, 100) == 'NONE'
    assert b.update(10.9, 332) == 'LOW_REPEAT'
    assert b.update(11.2, 400) == 'NONE'      # 11.3V 미만은 회복 아님
    assert b.update(11.4, 410) == 'NONE'
    assert b.update(11.4, 441) == 'RECOVERED'


def test_battery_noise_does_not_alert():
    b = BatteryMonitor(hold=30)
    assert b.update(10.9, 0) == 'NONE'
    assert b.update(11.5, 10) == 'NONE'
    assert b.update(10.9, 35) == 'NONE'


def test_state_change_callback():
    seen = []
    s = StateHolder(on_change=seen.append)
    s.set(AgentState.MOVING)
    s.set(AgentState.MOVING)
    assert seen == [AgentState.MOVING] and s.is_moving() and s.is_busy()


def test_json_store_roundtrip(tmp_path):
    st = JsonStore(tmp_path / 'm.json', [])
    assert st.load() == []
    st.save([{'id': 1, 'text': '우유 사기'}])
    assert st.load()[0]['text'] == '우유 사기'
    assert not (tmp_path / 'm.json.tmp').exists()


def test_json_store_default_is_copy(tmp_path):
    st = JsonStore(tmp_path / 'x.json', [])
    st.load().append(1)
    assert st.load() == []


def test_registry_turns_exception_into_failure():
    r = ToolRegistry()
    r.register(Tool('boom', 'x', {'type': 'object', 'properties': {}}, lambda a: 1 / 0))
    assert r.execute('boom', {}).startswith('실패:')
    assert r.execute('nope', {}).startswith('실패:')
    assert r.schemas()[0]['name'] == 'boom'
