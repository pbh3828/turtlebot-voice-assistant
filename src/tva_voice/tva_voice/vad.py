"""음성 구간 나누기 (05 3.1). ROS에 의존하지 않는다.

1단계 구현은 소리 크기(에너지) 기반이다. 주변 소음 크기를 따라가며,
소음보다 threshold_db 이상 큰 소리를 말소리로 본다. 말소리가 아닌 소리는
뒤의 Whisper 인식에서 걸러진다. Silero VAD로 바꿀 때는 speech_prob만 바꾸면 된다.
"""
from collections import deque
from dataclasses import dataclass
from typing import Optional

import numpy as np


@dataclass
class Segment:
    audio: np.ndarray       # int16, 앞 여유 포함
    peak_db: float


def level_db(chunk: np.ndarray) -> float:
    x = chunk.astype(np.float32) / 32768.0
    rms = float(np.sqrt(np.mean(x * x))) if x.size else 0.0
    return 20.0 * np.log10(max(rms, 1e-6))


class VadSegmenter:
    def __init__(self, sample_rate: int = 16000, threshold_db: float = 12.0, min_db: float = -48.0,
                 min_speech: float = 0.2, end_silence: float = 0.3, pad: float = 0.3,
                 max_len: float = 10.0, noise_init_db: float = -60.0) -> None:
        self.rate = sample_rate
        self.threshold_db = threshold_db
        self.min_db = min_db
        self.min_speech = min_speech
        self.end_silence = end_silence
        self.pad = pad
        self.max_len = max_len
        self.noise_db = noise_init_db
        self.reset()

    def reset(self) -> None:
        self._pre = deque()
        self._pre_len = 0
        self._buf = []
        self._buf_len = 0
        self._in_speech = False
        self._speech_run = 0
        self._silence_run = 0
        self._peak = -120.0

    def set_end_silence(self, seconds: float) -> None:
        self.end_silence = seconds

    def is_speech(self, db: float) -> bool:
        return db >= max(self.noise_db + self.threshold_db, self.min_db)

    def _track_noise(self, db: float, speech: bool) -> None:
        if not speech:
            a = 0.05 if db > self.noise_db else 0.2   # 조용해지면 빨리, 시끄러워지면 천천히 따라감
            self.noise_db += a * (db - self.noise_db)

    def feed(self, chunk: np.ndarray) -> Optional[Segment]:
        chunk = np.asarray(chunk, dtype=np.int16)
        n = len(chunk)
        db = level_db(chunk)
        speech = self.is_speech(db)
        if not self._in_speech:
            self._track_noise(db, speech)

        if not self._in_speech:
            self._pre.append(chunk)
            self._pre_len += n
            self._speech_run = self._speech_run + n if speech else 0
            if self._speech_run >= self.min_speech * self.rate:
                self._in_speech = True
                self._buf = list(self._pre)
                self._buf_len = self._pre_len
                self._pre.clear()
                self._pre_len = 0
                self._silence_run = 0
                self._peak = db
            else:
                keep = int((self.pad + self.min_speech) * self.rate)
                while self._pre_len - len(self._pre[0]) >= keep:
                    self._pre_len -= len(self._pre.popleft())
            return None

        self._buf.append(chunk)
        self._buf_len += n
        self._peak = max(self._peak, db)
        self._silence_run = 0 if speech else self._silence_run + n
        if self._silence_run >= self.end_silence * self.rate or self._buf_len >= self.max_len * self.rate:
            seg = Segment(np.concatenate(self._buf), self._peak)
            self.reset()
            return seg
        return None
