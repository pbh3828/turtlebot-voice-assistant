"""Claude 도구 등록과 실행 분배 (05 5.5)."""
import time
from dataclasses import dataclass
from typing import Callable, Dict, List


@dataclass
class Tool:
    name: str
    description: str
    input_schema: dict
    handler: Callable[[dict], str]


class ToolRegistry:
    def __init__(self, logger=None) -> None:
        self._tools: Dict[str, Tool] = {}
        self._logger = logger

    def register(self, tool: Tool) -> None:
        self._tools[tool.name] = tool

    def schemas(self) -> List[dict]:
        return [{'name': t.name, 'description': t.description, 'input_schema': t.input_schema}
                for t in self._tools.values()]

    def execute(self, name: str, args: dict) -> str:
        tool = self._tools.get(name)
        if tool is None:
            return f'실패: 알 수 없는 도구 {name}'
        start = time.monotonic()
        try:
            result = tool.handler(args or {})
        except Exception as e:  # 도구 오류는 밖으로 던지지 않는다 (07 7.3)
            result = f'실패: {e}'
        if self._logger:
            self._logger.info(f'도구 {name}({args}) -> {result} ({time.monotonic() - start:.2f}s)')
        return result if isinstance(result, str) else str(result)
