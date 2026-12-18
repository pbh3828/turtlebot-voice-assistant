import numpy as np

from tva_voice.sounds import RATE, silence, tone, wake_sound
from tva_voice.text_match import is_hallucination
from tva_voice.tts_engine import split_sentences, trim_silence
from tva_voice.vad import VadSegmenter, level_db

CH = 512


def feed_all(vad, audio):
    segs = []
    for i in range(0, len(audio) - CH + 1, CH):
        s = vad.feed(audio[i:i + CH])
        if s is not None:
            segs.append(s)
    return segs


def noise(secs, amp=60, seed=0):
    rng = np.random.default_rng(seed)
    return rng.normal(0, amp, int(RATE * secs)).astype(np.int16)


def test_level_db():
    assert level_db(np.zeros(CH, np.int16)) < -100
    assert -12 < level_db(tone(440, 0.1, 0.5)) < -6


def test_one_segment_with_padding():
    vad = VadSegmenter()
    audio = np.concatenate([noise(1.0), tone(300, 0.8, 0.3) + noise(0.8, seed=1), noise(1.0, seed=2)])
    segs = feed_all(vad, audio)
    assert len(segs) == 1
    secs = len(segs[0].audio) / RATE
    assert 0.8 + 0.3 <= secs <= 0.8 + 0.3 + 0.3 + 0.2 + 0.1   # 말 + 끝 무음 + 앞 여유


def test_short_click_is_ignored():
    vad = VadSegmenter()
    audio = np.concatenate([noise(1.0), tone(300, 0.06, 0.5), noise(1.0, seed=3)])
    assert feed_all(vad, audio) == []


def test_pause_splits_and_long_end_silence_joins():
    speech = tone(300, 0.6, 0.3)
    gap = noise(0.6, seed=4)
    audio = np.concatenate([noise(1.0), speech, gap, speech, noise(1.5, seed=5)])
    assert len(feed_all(VadSegmenter(end_silence=0.3), audio)) == 2
    assert len(feed_all(VadSegmenter(end_silence=1.0), audio)) == 1


def test_max_len_cuts():
    vad = VadSegmenter(max_len=2.0)
    audio = np.concatenate([noise(0.5), tone(300, 5.0, 0.3), noise(1.0, seed=6)])
    segs = feed_all(vad, audio)
    assert len(segs) >= 2
    assert len(segs[0].audio) <= 2.0 * RATE + CH


def test_noise_floor_adapts_to_fan():
    vad = VadSegmenter()
    fan = noise(3.0, amp=800, seed=7)      # 꾸준한 선풍기 소리
    assert feed_all(vad, fan) == [] or vad.noise_db > -40


def test_hallucination():
    assert is_hallucination('시청해 주셔서 감사합니다.')
    assert is_hallucination('  ')
    assert not is_hallucination('터틀아 지금 몇 시야')


def test_split_sentences():
    assert split_sentences('오후 3시예요. 회의 시간이에요!') == ['오후 3시예요.', '회의 시간이에요!']
    assert split_sentences('네. 좋아요.') == ['네. 좋아요.']
    long = '가' * 50 + ', ' + '나' * 50
    assert all(len(p) <= 80 for p in split_sentences(long))
    assert split_sentences('') == []


def test_sounds_and_trim():
    w = wake_sound()
    assert w.dtype == np.int16 and 0.15 < len(w) / RATE < 0.3
    x = np.concatenate([silence(1.0), tone(440, 0.5), silence(1.0)])
    assert len(trim_silence(x)) / RATE < 0.7
