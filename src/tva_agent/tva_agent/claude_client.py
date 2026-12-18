"""Claude API 호출과 도구 반복 (05 5.3)."""
import threading
from typing import Callable, List, Optional

from .tools.registry import ToolRegistry

TOO_LONG = '생각이 너무 길어졌어요. 다시 말씀해 주세요.'


class ClaudeUnavailable(Exception):
    """API 오류·타임아웃·인증 실패. AgentNode가 안내 멘트로 바꾼다 (SR-31)."""


def _blocks_text(blocks) -> str:
    return ''.join(getattr(b, 'text', '') for b in blocks if getattr(b, 'type', '') == 'text').strip()


class ClaudeClient:
    def __init__(self, model: str, system_prompt: Callable[[], str], max_rounds: int = 8,
                 history_turns: int = 10, timeout: float = 10.0, max_tokens: int = 512,
                 client=None) -> None:
        self.model = model
        self.system_prompt = system_prompt
        self.max_rounds = max_rounds
        self.history_turns = history_turns
        self.timeout = timeout
        self.max_tokens = max_tokens
        self.history: List[dict] = []
        if client is None:
            import anthropic  # 시험에서는 가짜 client를 넣는다
            client = anthropic.Anthropic(max_retries=0)
        self._client = client

    def reset(self) -> None:
        self.history = []

    def _create(self, messages: List[dict], tools: List[dict]):
        try:
            return self._client.messages.create(
                model=self.model, max_tokens=self.max_tokens, system=self.system_prompt(),
                tools=tools, messages=messages, timeout=self.timeout)
        except Exception as e:  # anthropic.APIError, httpx 오류 등
            raise ClaudeUnavailable(f'{type(e).__name__}: {e}') from e

    def run(self, text: str, registry: ToolRegistry,
            on_speak: Optional[Callable[[str], None]] = None,
            cancel: Optional[threading.Event] = None) -> str:
        """명령 하나를 처리하고 최종 대답을 돌려준다. 취소되면 빈 문자열."""
        messages = list(self.history) + [{'role': 'user', 'content': text}]
        tools = registry.schemas()
        for _ in range(self.max_rounds):
            if cancel is not None and cancel.is_set():
                return ''
            resp = self._create(messages, tools)
            messages.append({'role': 'assistant', 'content': resp.content})
            spoken = _blocks_text(resp.content)
            if resp.stop_reason != 'tool_use':
                self._remember(text, spoken)
                return spoken
            if spoken and on_speak is not None:
                on_speak(spoken)  # "책상 자리로 갈게요"를 도구 실행 전에 먼저 말한다
            results = []
            for block in resp.content:
                if getattr(block, 'type', '') == 'tool_use':
                    if cancel is not None and cancel.is_set():
                        return ''
                    out = registry.execute(block.name, block.input or {})
                    results.append({'type': 'tool_result', 'tool_use_id': block.id, 'content': out})
            messages.append({'role': 'user', 'content': results})
        self._remember(text, TOO_LONG)
        return TOO_LONG

    def _remember(self, user_text: str, reply: str) -> None:
        """텍스트만 기억한다. 도구 호출 내역은 넣지 않는다 (05 5.3, SR-08)."""
        self.history += [{'role': 'user', 'content': user_text},
                         {'role': 'assistant', 'content': reply or '(대답 없음)'}]
        self.history = self.history[-self.history_turns * 2:]
