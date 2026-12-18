"""에이전트 상태 (05 5.1)."""
import threading
from enum import Enum
from typing import Callable, Optional


class AgentState(Enum):
    IDLE = '대기'
    THINKING = '처리중'
    MOVING = '이동중'
    SEARCHING = '탐색중'
    ALERT_MOVING = '알림이동'
    ALERTING = '알림'


MOVING_STATES = {AgentState.MOVING, AgentState.SEARCHING, AgentState.ALERT_MOVING}


class StateHolder:
    def __init__(self, on_change: Optional[Callable[[AgentState], None]] = None) -> None:
        self._state = AgentState.IDLE
        self._lock = threading.Lock()
        self._on_change = on_change

    def get(self) -> AgentState:
        with self._lock:
            return self._state

    def set(self, state: AgentState) -> None:
        with self._lock:
            changed = state != self._state
            self._state = state
        if changed and self._on_change:
            self._on_change(state)

    def is_busy(self) -> bool:
        return self.get() != AgentState.IDLE

    def is_moving(self) -> bool:
        return self.get() in MOVING_STATES
