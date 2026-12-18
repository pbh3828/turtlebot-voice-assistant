"""Claude API 호출과 도구 반복 (05 5.3)."""
import threading
from typing import Callable, List, Optional

from .tools.registry import ToolRegistry

TOO_LONG = '생각이 너무 길어졌어요. 다시 말씀해 주세요.'


class ClaudeUnavailable(Exception):
    """API 오류·타임아웃·인증 실패. AgentNode가 안내 멘트로 바꾼다 (SR-31)."""


def _action_note(name: str, args: dict, result: str, limit: int = 120) -> str:
    arg = ', '.join(f'{k}={v}' for k, v in args.items())
    note = f'{name}({arg}) -> {result}'
    return note if len(note) <= limit else note[:limit] + '…'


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
        actions: List[str] = []
        for _ in range(self.max_rounds):
            if cancel is not None and cancel.is_set():
                return ''
            resp = self._create(messages, tools)
            messages.append({'role': 'assistant', 'content': resp.content})
            spoken = _blocks_text(resp.content)
            if resp.stop_reason != 'tool_use':
                self._remember(text, spoken, actions)
                return spoken
            if spoken and on_speak is not None:
                on_speak(spoken)  # "책상 자리로 갈게요"를 도구 실행 전에 먼저 말한다
            results = []
            for block in resp.content:
                if getattr(block, 'type', '') == 'tool_use':
                    if cancel is not None and cancel.is_set():
                        return ''
                    out = registry.execute(block.name, block.input or {})
                    actions.append(_action_note(block.name, block.input or {}, out))
                    results.append({'type': 'tool_result', 'tool_use_id': block.id, 'content': out})
            messages.append({'role': 'user', 'content': results})
        self._remember(text, TOO_LONG, actions)
        return TOO_LONG

    def _remember(self, user_text: str, reply: str, actions: Optional[List[str]] = None) -> None:
        """대답과 함께 실제로 실행한 도구를 짧게 적어 기억한다 (05 5.3, SR-08).

        도구 기록이 없으면 다음 명령에서 Claude가 지난 일을 했는지 확인하지 못해
        같은 도구를 다시 실행할 수 있다 (2026-12-19 시험: 타이머 중복).
        """
        content = reply or '(대답 없음)'
        if actions:
            content += '\n[실행한 도구: ' + '; '.join(actions) + ']'
        self.history += [{'role': 'user', 'content': user_text},
                         {'role': 'assistant', 'content': content}]
        self.history = self.history[-self.history_turns * 2:]
