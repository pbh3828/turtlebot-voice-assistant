"""호출어·정지어 텍스트 매칭 (05 3.2). ROS에 의존하지 않는다."""
import re

DEFAULT_WAKE_WORDS = ['터틀아', '터틀', '터들아', '거틀아']
DEFAULT_STOP_WORDS = ['멈춰', '정지', '스톱', '그만']

_STRIP = re.compile(r'[\s\.,!?~·…"\'\-]+')


def normalize(text: str) -> str:
    """공백과 문장부호를 지우고 소문자로 바꾼다."""
    return _STRIP.sub('', text).lower()


def find_wake(text: str, wake_words=DEFAULT_WAKE_WORDS, window: int = 6) -> tuple[bool, str]:
    """앞부분 window 글자 안에 호출어가 있으면 (True, 호출어 뒤 나머지 원문)."""
    norm = normalize(text)
    head = norm[:window]
    for word in sorted(wake_words, key=len, reverse=True):
        w = normalize(word)
        idx = head.find(w)
        if idx >= 0:
            rest_norm = norm[idx + len(w):]
            return True, _rest_from_original(text, len(rest_norm))
    return False, ''


def _rest_from_original(text: str, rest_len: int) -> str:
    """정규화된 나머지 길이만큼 원문 끝에서 잘라 공백·문장부호를 정리한다."""
    if rest_len == 0:
        return ''
    count = 0
    for i in range(len(text) - 1, -1, -1):
        if not _STRIP.fullmatch(text[i]):
            count += 1
            if count == rest_len:
                return text[i:].strip(' ,.!?~')
    return text.strip()


def has_stop(text: str, stop_words=DEFAULT_STOP_WORDS, max_len: int = 4) -> bool:
    """전체가 max_len 글자 이하이고 정지어를 포함할 때만 True."""
    norm = normalize(text)
    if not norm or len(norm) > max_len:
        return False
    return any(normalize(w) in norm for w in stop_words)


# Whisper가 조용한 소리나 잡음에서 자주 지어내는 문장 (시험하며 추가)
HALLUCINATIONS = ['시청해주셔서감사합니다', '구독과좋아요', '구독좋아요', '좋아요와구독',
                  'mbc뉴스', '다음영상에서만나요', '자막제공', '끝까지시청']


def is_hallucination(text: str) -> bool:
    norm = normalize(text)
    if not norm:
        return True
    return any(h in norm for h in HALLUCINATIONS)
