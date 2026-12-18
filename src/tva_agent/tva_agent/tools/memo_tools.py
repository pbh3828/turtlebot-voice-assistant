"""Claude 도구: add_memo, read_memos, delete_memo (05 5.6, 6장)."""
from ..timeutil import now_kst
from .context import ToolContext
from .registry import Tool, ToolRegistry


def register(registry: ToolRegistry, ctx: ToolContext) -> None:
    store = ctx.stores.memos

    def add_memo(args: dict) -> str:
        text = str(args.get('text') or '').strip()
        if not text:
            return '실패: 메모 내용이 비어 있음'
        if len(text) > 200:
            return '실패: 메모는 200자까지'
        memos = store.load()
        new_id = max((m['id'] for m in memos), default=0) + 1
        memos.append({'id': new_id, 'text': text, 'created': now_kst().isoformat(timespec='seconds')})
        store.save(memos)
        return f'메모 {new_id}번 저장: {text}'

    def read_memos(_args: dict) -> str:
        memos = store.load()
        if not memos:
            return '메모 없음'
        return f'메모 {len(memos)}개: ' + ' / '.join(f"{m['id']}번 {m['text']}" for m in memos)

    def delete_memo(args: dict) -> str:
        try:
            memo_id = int(args.get('id'))
        except (TypeError, ValueError):
            return '실패: 지울 메모 번호가 필요함'
        memos = store.load()
        kept = [m for m in memos if m['id'] != memo_id]
        if len(kept) == len(memos):
            return f'실패: {memo_id}번 메모 없음'
        store.save(kept)
        return f'{memo_id}번 메모 삭제'

    registry.register(Tool(
        'add_memo', '메모를 저장한다. 로봇을 다시 켜도 남는다.',
        {'type': 'object', 'properties': {'text': {'type': 'string', 'description': '메모 내용'}},
         'required': ['text']},
        add_memo))
    registry.register(Tool('read_memos', '저장된 메모를 번호와 함께 모두 읽는다.',
                           {'type': 'object', 'properties': {}}, read_memos))
    registry.register(Tool(
        'delete_memo', '번호로 메모를 지운다. 번호를 모르면 먼저 read_memos를 쓴다.',
        {'type': 'object', 'properties': {'id': {'type': 'integer'}}, 'required': ['id']},
        delete_memo))
