"""faster-whisper 모델 불러오기·인식 (05 3.3, 3.4).

GPU(cuda)로 먼저 열고, 안 되면 int8 → CPU 순서로 낮춘다.
pip로 설치한 cuBLAS·cuDNN(nvidia-*-cu12)이 있으면 먼저 불러 둔다.
"""
import ctypes
import glob
import os
import site
from dataclasses import dataclass

import numpy as np


def preload_cuda_libs() -> int:
    """~/.local 등에 pip로 깔린 nvidia 라이브러리를 미리 연다. 연 개수를 돌려준다."""
    dirs = []
    for base in site.getsitepackages() + [site.getusersitepackages()]:
        dirs += glob.glob(os.path.join(base, 'nvidia', '*', 'lib'))
    count = 0
    for pattern in ('libcublasLt.so*', 'libcublas.so*', 'libcudnn*.so*'):
        for d in dirs:
            for f in sorted(glob.glob(os.path.join(d, pattern))):
                try:
                    ctypes.CDLL(f, mode=ctypes.RTLD_GLOBAL)
                    count += 1
                except OSError:
                    pass
    return count


@dataclass
class Result:
    text: str
    avg_logprob: float
    no_speech_prob: float


class Whisper:
    def __init__(self, model: str, device: str = 'cuda', compute_type: str = 'int8_float16',
                 log=print) -> None:
        preload_cuda_libs()
        from faster_whisper import WhisperModel
        tries = [(device, compute_type)]
        if device == 'cuda':
            tries += [('cuda', 'int8'), ('cpu', 'int8')]
        last = None
        for dev, ct in tries:
            try:
                self.model = WhisperModel(model, device=dev, compute_type=ct)
                self._warmup()
                self.device, self.compute_type = dev, ct
                log(f'Whisper {model} 준비 ({dev}, {ct})')
                return
            except Exception as e:  # 드라이버·라이브러리 문제
                last = e
                log(f'Whisper {model} ({dev}, {ct}) 실패: {e}')
        raise RuntimeError(f'Whisper 모델을 열 수 없음: {last}')

    def _warmup(self) -> None:
        self.transcribe(np.zeros(16000, dtype=np.int16), beam_size=1)

    def transcribe(self, audio: np.ndarray, beam_size: int = 5, hotwords: str = '') -> Result:
        x = np.asarray(audio, dtype=np.float32) / 32768.0
        kw = dict(language='ko', beam_size=beam_size, condition_on_previous_text=False,
                  without_timestamps=True, vad_filter=False)
        if hotwords:
            kw['hotwords'] = hotwords
        try:
            segs, _info = self.model.transcribe(x, **kw)
        except TypeError:  # 오래된 버전에는 hotwords가 없다
            kw.pop('hotwords', None)
            segs, _info = self.model.transcribe(x, **kw)
        segs = list(segs)
        if not segs:
            return Result('', -10.0, 1.0)
        text = ''.join(s.text for s in segs).strip()
        lp = float(np.mean([s.avg_logprob for s in segs]))
        ns = float(max(s.no_speech_prob for s in segs))
        return Result(text, lp, ns)
