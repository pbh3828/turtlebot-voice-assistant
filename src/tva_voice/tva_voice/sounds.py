"""효과음 만들기 (06 2.3). 파일 대신 코드로 짧은 소리를 만든다. 16kHz int16."""
import numpy as np

RATE = 16000


def tone(freq: float, secs: float, volume: float = 0.3) -> np.ndarray:
    t = np.arange(int(RATE * secs)) / RATE
    x = np.sin(2 * np.pi * freq * t)
    fade = min(len(t) // 4, int(RATE * 0.01))
    env = np.ones_like(x)
    env[:fade] = np.linspace(0, 1, fade)
    env[-fade:] = np.linspace(1, 0, fade)
    return (x * env * volume * 32767).astype(np.int16)


def silence(secs: float) -> np.ndarray:
    return np.zeros(int(RATE * secs), dtype=np.int16)


def wake_sound() -> np.ndarray:
    """듣기 시작: 낮은 음 → 높은 음."""
    return np.concatenate([tone(880, 0.07), silence(0.03), tone(1320, 0.09)])
