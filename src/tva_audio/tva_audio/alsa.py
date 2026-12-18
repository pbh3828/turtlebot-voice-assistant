"""arecord / aplay 명령으로 ALSA 장치를 쓰는 도우미 (05 2장).

sounddevice 대신 로봇에 이미 있는 alsa-utils를 쓴다. 추가 설치가 없고,
2.7 단계에서 같은 명령으로 녹음·재생을 확인했기 때문이다.
"""
from typing import List


def alsa_device(name: str) -> str:
    """'M1A' → 'plughw:CARD=M1A,DEV=0'. 이미 ':'가 있으면 그대로 쓴다."""
    name = (name or '').strip()
    if not name or name == 'default':
        return 'default'
    return name if ':' in name else f'plughw:CARD={name},DEV=0'


def _fmt(rate: int) -> List[str]:
    return ['-t', 'raw', '-f', 'S16_LE', '-r', str(rate), '-c', '1']


def arecord_cmd(device: str, rate: int) -> List[str]:
    return ['arecord', '-q', '-D', alsa_device(device)] + _fmt(rate)


def aplay_cmd(device: str, rate: int) -> List[str]:
    return ['aplay', '-q', '-D', alsa_device(device)] + _fmt(rate)
