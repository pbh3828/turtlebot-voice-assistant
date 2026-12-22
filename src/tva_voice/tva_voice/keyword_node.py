"""호출어·정지어 감지 (05 3.3).

/audio/mic → 음성 구간 나누기 → Whisper small로 빠르게 받아쓰기
- 짧은 정지어("멈춰")        → /voice/stop
- 대기 중 "터틀아 ..."       → /voice/wake, 뒤에 말이 있으면 continue_window(0.8초) 동안 이어지는 말을
                              기다렸다가 합쳐서 /voice/utterance ("터틀아 오늘 … 일정 알려줘" 잘림 방지)
- 대기 중 "터틀아"만         → 듣기 상태(1초 무음까지 기다림, 5초 안에 말이 없으면 대기)
- 듣기 상태의 다음 말        → /voice/utterance
- 로봇이 말하는 중(/audio/playing)에는 정지어만 듣는다.
"""
import array
import queue
import threading
import time

import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy
from std_msgs.msg import Bool, Empty
from tva_interfaces.msg import AudioChunk

from .text_match import find_wake, has_stop, is_hallucination
from .vad import Segment, VadSegmenter
from .whisper_engine import Whisper


def to_numpy(data) -> np.ndarray:
    if isinstance(data, array.array):
        return np.frombuffer(data, dtype=np.int16)
    return np.asarray(data, dtype=np.int16)


class KeywordNode(Node):
    def __init__(self) -> None:
        super().__init__('keyword')
        p = self.declare_parameter
        p('wake_words', ['터틀아', '터틀', '터들아', '거틀아'])
        p('stop_words', ['멈춰', '정지', '스톱', '그만'])
        p('end_silence', 0.3)
        p('listen_end_silence', 1.0)
        p('continue_window', 0.8)
        p('max_utterance', 10.0)
        p('listen_timeout', 5.0)
        p('quick_model', 'small')
        p('compute_type', 'int8_float16')
        p('threshold_db', 12.0)
        p('min_db', -48.0)
        g = lambda n: self.get_parameter(n).value  # noqa: E731
        self.wake_words = list(g('wake_words'))
        self.stop_words = list(g('stop_words'))
        self.end_silence = float(g('end_silence'))
        self.listen_end_silence = float(g('listen_end_silence'))
        self.listen_timeout = float(g('listen_timeout'))
        self.continue_window = float(g('continue_window'))

        self.vad = VadSegmenter(end_silence=self.end_silence, max_len=float(g('max_utterance')),
                                threshold_db=float(g('threshold_db')), min_db=float(g('min_db')))
        self.whisper = Whisper(g('quick_model'), 'cuda', g('compute_type'), log=self.get_logger().info)

        self.wake_pub = self.create_publisher(Empty, 'voice/wake', 10)
        self.stop_pub = self.create_publisher(Empty, 'voice/stop', 10)
        self.utt_pub = self.create_publisher(AudioChunk, 'voice/utterance',
                                             QoSProfile(depth=5, reliability=ReliabilityPolicy.RELIABLE))
        self.create_subscription(AudioChunk, 'audio/mic', self._on_mic,
                                 QoSProfile(depth=50, reliability=ReliabilityPolicy.BEST_EFFORT))
        self.create_subscription(Bool, 'audio/playing', self._on_playing, 10)

        self.state = 'IDLE'
        self.playing = False
        self._listen_deadline = 0.0
        self._pending = None      # 호출어와 같이 들은 말 (이어지는 말을 기다리는 중)
        self._lock = threading.Lock()
        self._segments: 'queue.Queue[Segment]' = queue.Queue(maxsize=5)
        self._last_mic = 0.0
        threading.Thread(target=self._worker, daemon=True).start()
        self.create_timer(0.1, self._on_timer)
        self.get_logger().info(f'keyword 준비 완료. 호출어: {", ".join(self.wake_words)}')

    # ----------------------------------------------------------------- 입력
    def _on_playing(self, msg: Bool) -> None:
        self.playing = msg.data

    def _on_mic(self, msg: AudioChunk) -> None:
        self._last_mic = time.monotonic()
        seg = self.vad.feed(to_numpy(msg.data))
        if seg is not None:
            try:
                self._segments.put_nowait(seg)
            except queue.Full:
                self.get_logger().warn('처리할 음성이 밀려 하나를 버렸습니다')

    def _on_timer(self) -> None:
        with self._lock:
            if self.state == 'CONTINUE' and time.monotonic() > self._listen_deadline \
                    and not self.vad._in_speech:
                self.get_logger().info('→ 명령 (이어지는 말 없음)')
                self._send_audio(self._pending)
                self._to_idle()
        if self.state == 'LISTENING' and time.monotonic() > self._listen_deadline \
                and not self.vad._in_speech:
            self.get_logger().info('듣기 시간이 지나 대기로 돌아갑니다')
            self._to_idle()
        if self._last_mic and time.monotonic() - self._last_mic > 3.0:
            self.get_logger().warn('/audio/mic가 3초째 안 들어옵니다. 로봇의 audio_capture를 확인하세요.',
                                   throttle_duration_sec=30.0)

    # ----------------------------------------------------------------- 처리
    def _worker(self) -> None:
        while rclpy.ok():
            try:
                seg = self._segments.get(timeout=0.5)
            except queue.Empty:
                continue
            try:
                with self._lock:
                    self._handle_segment(seg)
            except Exception as e:
                self.get_logger().error(f'구간 처리 오류: {e!r}')

    def _handle_segment(self, seg: Segment) -> None:
        r = self.whisper.transcribe(seg.audio, beam_size=1, hotwords=' '.join(self.wake_words[:1]))
        text = r.text
        secs = len(seg.audio) / 16000
        if not text or is_hallucination(text) or r.no_speech_prob > 0.8:
            self.get_logger().debug(f'무시 ({secs:.1f}초): {text!r}')
            return
        self.get_logger().info(f'들음 ({secs:.1f}초, {self.state}{", 재생중" if self.playing else ""}): {text}')

        if has_stop(text, self.stop_words):
            self.stop_pub.publish(Empty())
            self.get_logger().info('→ 정지')
            self._to_idle()
            return
        if self.state == 'CONTINUE':  # 호출어 뒤에 잠깐 쉬고 이어서 한 말
            gap = np.zeros(int(16000 * 0.2), dtype=np.int16)
            self.get_logger().info('→ 명령 (이어서 합침)')
            self._send_audio(np.concatenate([self._pending, gap, seg.audio]))
            self._to_idle()
            return
        if self.playing:
            return
        if self.state == 'IDLE':
            found, rest = find_wake(text, self.wake_words)
            if not found:
                return
            self.wake_pub.publish(Empty())
            if len(rest.replace(' ', '')) >= 2:
                self.get_logger().info(f'→ 이어지는 말 기다림: {rest}')
                self.state = 'CONTINUE'
                self._pending = seg.audio
                self.vad.set_end_silence(self.listen_end_silence)
                self._listen_deadline = time.monotonic() + self.continue_window
            else:
                self.get_logger().info('→ 듣기 시작')
                self.state = 'LISTENING'
                self.vad.set_end_silence(self.listen_end_silence)
                self._listen_deadline = time.monotonic() + self.listen_timeout
        elif self.state == 'LISTENING':
            self.get_logger().info('→ 명령')
            self._send_audio(seg.audio)
            self._to_idle()

    def _send_audio(self, audio: np.ndarray) -> None:
        msg = AudioChunk()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.sample_rate = 16000
        msg.channels = 1
        msg.data = array.array('h', audio.astype(np.int16).tobytes())
        msg.is_final = True
        self.utt_pub.publish(msg)

    def _to_idle(self) -> None:
        self.state = 'IDLE'
        self._pending = None
        self.vad.set_end_silence(self.end_silence)


def main(args=None) -> None:
    rclpy.init(args=args)
    node = KeywordNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
