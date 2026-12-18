"""도구가 공유하는 객체 (05 5.5)."""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable

from ..scheduler import Scheduler
from ..stores import Stores
from ..timeutil import now_kst


@dataclass
class ToolContext:
    stores: Stores
    scheduler: Scheduler
    clock: Callable[[], datetime] = field(default=now_kst)
