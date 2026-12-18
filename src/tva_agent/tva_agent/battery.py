"""배터리 감시 (05 5.10)."""
from typing import Literal, Optional

Event = Literal['NONE', 'LOW_FIRST', 'LOW_REPEAT', 'RECOVERED']


class BatteryMonitor:
    def __init__(self, low_v: float = 11.0, hold: float = 30.0, repeat: float = 300.0,
                 recover_margin: float = 0.3) -> None:
        self.low_v = low_v
        self.hold = hold
        self.repeat = repeat
        self.recover_v = low_v + recover_margin
        self._low_since: Optional[float] = None
        self._high_since: Optional[float] = None
        self._alerted = False
        self._last_alert = 0.0

    def update(self, voltage: float, now: float) -> Event:
        if voltage <= self.low_v:
            self._high_since = None
            if self._low_since is None:
                self._low_since = now
            if not self._alerted and now - self._low_since >= self.hold:
                self._alerted = True
                self._last_alert = now
                return 'LOW_FIRST'
            if self._alerted and now - self._last_alert >= self.repeat:
                self._last_alert = now
                return 'LOW_REPEAT'
            return 'NONE'
        self._low_since = None
        if self._alerted and voltage >= self.recover_v:
            if self._high_since is None:
                self._high_since = now
            if now - self._high_since >= self.hold:
                self._alerted = False
                self._high_since = None
                return 'RECOVERED'
        elif voltage < self.recover_v:
            self._high_since = None
        return 'NONE'
