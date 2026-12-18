"""음성 합성 (05 3.5). /voice_reply → 문장별 합성 → /audio/speaker (로봇 스피커)

- /voice/wake: 효과음 재생
- /voice/stop: 합성 대기열을 비우고 진행 중인 대답을 버린다
- 자주 쓰는 고정 문장은 시작할 때 미리 합성해 둔다
"""
import array
import queue
import threading
from datetime import datetime, timedelta, timezone

import numpy as np
import rclpy
from rclpy.callback_groups import MutuallyExclusiveCallbackGroup
from rclpy.executors import MultiThreadedExecutor
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy
from std_msgs.msg import Empty, String
from tva_interfaces.msg import AudioChunk

from .sounds import wake_sound
from .tts_engine import TtsEngine, split_sentences

KST = timezone(timedelta(hours=9))
FIXED = ['멈췄어요.', '잘 못 들었어요. 다시 말씀해 주세요.',
         '지금 이동 중이에요. 멈추려면 멈춰라고 말해 주세요.',
         '지금은 생각을 할 수 없어요. 인터넷을 확인해 주세요.', '준비됐어요.']


class TtsNode(Node):
    def __init__(self) -> None:
        super().__init__('tts')
        p = self.declare_parameter
        p('engine', 'edge')
        p('voice', 'ko-KR-SunHiNeural')
        p('speech_rate', '+0%')
        p('volume', 0.8)
        p('night_volume', 0.5)
        p('night_start', 23)
        p('night_end', 7)
        p('send_chunk', 4096)
        g = lambda n: self.get_parameter(n).value  # noqa: E731
        self.volume = float(g('volume'))
        self.night_volume = float(g('night_volume'))
        self.night = (int(g('night_start')), int(g('night_end')))
        self.send_chunk = int(g('send_chunk'))
        self.engine = TtsEngine(g('engine'), g('voice'), g('speech_rate'), log=self.get_logger().warn)

        self.pub = self.create_publisher(AudioChunk, 'audio/speaker',
                                         QoSProfile(depth=500, reliability=ReliabilityPolicy.RELIABLE))
        cg = MutuallyExclusiveCallbackGroup()
        self.create_subscription(String, 'voice_reply', self._on_reply, 10)
        self.create_subscription(Empty, 'voice/wake', self._on_wake, 10, callback_group=cg)
        self.create_subscription(Empty, 'voice/stop', self._on_stop, 10, callback_group=cg)

        self._cache = {}
        self._jobs: 'queue.Queue[tuple[int, str]]' = queue.Queue()
        self._gen = 0
        self._wake = wake_sound()
        threading.Thread(target=self._worker, daemon=True).start()
        threading.Thread(target=self._warm_cache, daemon=True).start()
        self.get_logger().info(f'tts 준비 완료 (engine={g("engine")}, voice={g("voice")})')

    # ---------------------------------------------------------------- 콜백
    def _on_reply(self, msg: String) -> None:
        if msg.data.strip():
            self._jobs.put((self._gen, msg.data))

    def _on_wake(self, _msg: Empty) -> None:
        self._send(self._wake, scale=False)

    def _on_stop(self, _msg: Empty) -> None:
        self._gen += 1
        while not self._jobs.empty():
            try:
                self._jobs.get_nowait()
            except queue.Empty:
                break

    # ---------------------------------------------------------------- 합성
    def _warm_cache(self) -> None:
        for s in FIXED:
            try:
                self._cache[s] = self.engine.synthesize(s)
            except Exception as e:
                self.get_logger().warn(f'고정 문장 미리 합성 실패: {e!r}')
                return
        self.get_logger().info(f'고정 문장 {len(self._cache)}개 미리 합성')

    def _synthesize(self, sentence: str) -> np.ndarray:
        if sentence in self._cache:
            return self._cache[sentence]
        return self.engine.synthesize(sentence)

    def _worker(self) -> None:
        while rclpy.ok():
            try:
                gen, text = self._jobs.get(timeout=0.5)
            except queue.Empty:
                continue
            sentences = [text] if text in self._cache else split_sentences(text)
            for i, s in enumerate(sentences):
                if gen != self._gen:
                    break
                try:
                    audio = self._synthesize(s)
                except Exception as e:
                    self.get_logger().error(f'합성 실패, 이 문장은 건너뜀: {e!r}')
                    continue
                if gen != self._gen:
                    break
                self._send(audio, final=(i == len(sentences) - 1))

    def _current_volume(self) -> float:
        h = datetime.now(KST).hour
        start, end = self.night
        night = (h >= start or h < end) if start > end else (start <= h < end)
        return self.night_volume if night else self.volume

    def _send(self, audio: np.ndarray, final: bool = True, scale: bool = True) -> None:
        if scale:
            audio = (audio.astype(np.float32) * self._current_volume()).astype(np.int16)
        n = self.send_chunk
        count = max(1, (len(audio) + n - 1) // n)
        for k in range(count):
            msg = AudioChunk()
            msg.header.stamp = self.get_clock().now().to_msg()
            msg.sample_rate = 16000
            msg.channels = 1
            msg.data = array.array('h', audio[k * n:(k + 1) * n].astype(np.int16).tobytes())
            msg.is_final = final and k == count - 1
            self.pub.publish(msg)


def main(args=None) -> None:
    rclpy.init(args=args)
    node = TtsNode()
    executor = MultiThreadedExecutor()
    executor.add_node(node)
    try:
        executor.spin()
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
