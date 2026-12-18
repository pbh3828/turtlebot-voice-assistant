"""음성 합성 엔진 (05 3.5). 문장 → 16kHz int16 numpy.

- edge: Microsoft Edge 온라인 음성 (pip edge-tts). 한국어 자연스러움이 좋다.
- gtts: Google 번역 음성 (pip gTTS). edge가 안 될 때 예비.
둘 다 인터넷이 필요하다. Claude도 인터넷이 필요하므로 1단계는 온라인 합성을 쓰고,
MeloTTS(오프라인)는 나중에 엔진으로 추가한다.
"""
import asyncio
import io
import re
import shutil
import subprocess

import numpy as np

RATE = 16000


def split_sentences(text: str, max_len: int = 80) -> list:
    """문장 끝(. ? ! 요 다)에서 나눈다. 너무 짧은 조각은 앞 문장에 붙인다."""
    text = re.sub(r'\s+', ' ', text or '').strip()
    if not text:
        return []
    parts = [p.strip() for p in re.split(r'(?<=[\.\?\!。])\s+', text) if p.strip()]
    out, carry = [], ''
    for p in parts:
        p = f'{carry} {p}'.strip() if carry else p
        carry = ''
        if len(p) < 4:          # "네." 같은 짧은 조각은 이웃 문장에 붙인다
            if out:
                out[-1] += ' ' + p
            else:
                carry = p
        else:
            out.append(p)
    if carry:
        out.append(carry)
    final = []
    for p in out:
        while len(p) > max_len:
            cut = p.rfind(',', 0, max_len)
            cut = cut + 1 if cut > 10 else max_len
            final.append(p[:cut].strip())
            p = p[cut:].strip()
        if p:
            final.append(p)
    return final


def decode_mp3(data: bytes) -> np.ndarray:
    """mp3 바이트 → 16kHz 모노 int16. faster-whisper의 PyAV 디코더, 없으면 ffmpeg."""
    try:
        from faster_whisper.audio import decode_audio
        x = decode_audio(io.BytesIO(data), sampling_rate=RATE)
        return (np.clip(x, -1, 1) * 32767).astype(np.int16)
    except ImportError:
        pass
    if not shutil.which('ffmpeg'):
        raise RuntimeError('mp3를 풀 수 없음: faster-whisper 또는 ffmpeg가 필요')
    out = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', 'pipe:0', '-f', 's16le',
                          '-ac', '1', '-ar', str(RATE), 'pipe:1'],
                         input=data, capture_output=True, check=True).stdout
    return np.frombuffer(out, dtype=np.int16).copy()


class TtsEngine:
    def __init__(self, engine: str = 'edge', voice: str = 'ko-KR-SunHiNeural', rate: str = '+0%',
                 log=print) -> None:
        self.engine = engine
        self.voice = voice
        self.rate = rate
        self.log = log

    def synthesize(self, sentence: str) -> np.ndarray:
        order = [self.engine] + [e for e in ('edge', 'gtts') if e != self.engine]
        last = None
        for eng in order:
            try:
                mp3 = self._edge(sentence) if eng == 'edge' else self._gtts(sentence)
                return trim_silence(decode_mp3(mp3))
            except Exception as e:
                last = e
                self.log(f'{eng} 합성 실패: {e!r}')
        raise RuntimeError(f'음성 합성 실패: {last}')

    def _edge(self, text: str) -> bytes:
        import edge_tts

        async def run() -> bytes:
            buf = bytearray()
            comm = edge_tts.Communicate(text, self.voice, rate=self.rate)
            async for chunk in comm.stream():
                if chunk.get('type') == 'audio':
                    buf += chunk['data']
            return bytes(buf)
        data = asyncio.run(asyncio.wait_for(run(), timeout=10))
        if not data:
            raise RuntimeError('edge-tts가 빈 소리를 돌려줌')
        return data

    def _gtts(self, text: str) -> bytes:
        from gtts import gTTS
        buf = io.BytesIO()
        gTTS(text, lang='ko', timeout=10).write_to_fp(buf)
        return buf.getvalue()


def trim_silence(x: np.ndarray, thresh: int = 300, keep: float = 0.05) -> np.ndarray:
    """앞뒤 무음을 줄인다 (문장 사이 끊김 줄이기)."""
    idx = np.nonzero(np.abs(x) > thresh)[0]
    if idx.size == 0:
        return x
    k = int(RATE * keep)
    return x[max(0, idx[0] - k): idx[-1] + k]
