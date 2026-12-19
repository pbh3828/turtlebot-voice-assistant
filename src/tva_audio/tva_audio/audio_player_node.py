"""/audio/speaker 조각을 스피커폰으로 재생한다 (05 2.2).

- 조각이 들어오면 aplay를 열어 표준 입력으로 쓴다.
- 큐가 빈 채로 0.3초가 지나면 aplay를 닫고 /audio/playing=false를 보낸다.
- /voice/stop을 받으면 큐를 비우고 aplay를 바로 끝낸다.
"""
import array
import queue
import subprocess
import threading
import time

import rclpy
from rclpy.callback_groups import MutuallyExclusiveCallbackGroup
from rclpy.executors import MultiThreadedExecutor
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy
from std_msgs.msg import Bool, Empty
from tva_interfaces.msg import AudioChunk

from .alsa import alsa_device, aplay_cmd

TAIL = 0.3  # 스피커 잔향이 마이크로 들어오는 시간


class AudioPlayerNode(Node):
    def __init__(self) -> None:
        super().__init__('audio_player')
        self.declare_parameter('device', 'M1A')
        self.declare_parameter('sample_rate', 16000)
        self.device = self.get_parameter('device').value
        self.rate = int(self.get_parameter('sample_rate').value)

        self.playing_pub = self.create_publisher(Bool, 'audio/playing', 10)
        self.create_subscription(AudioChunk, 'audio/speaker', self._on_speaker,
                                 QoSProfile(depth=500, reliability=ReliabilityPolicy.RELIABLE))
        self.create_subscription(Empty, 'voice/stop', self._on_stop, 10,
                                 callback_group=MutuallyExclusiveCallbackGroup())
        self._queue: 'queue.Queue[bytes]' = queue.Queue()
        self._proc = None
        self._lock = threading.Lock()
        self._playing = False
        self._generation = 0
        self._set_playing(False)
        threading.Thread(target=self._play_loop, daemon=True).start()
        self.get_logger().info(f'audio_player 시작: {alsa_device(self.device)}, {self.rate}Hz')

    def _set_playing(self, value: bool) -> None:
        self._playing = value
        self.playing_pub.publish(Bool(data=value))

    def _on_speaker(self, msg: AudioChunk) -> None:
        if msg.sample_rate and msg.sample_rate != self.rate:
            self.get_logger().warn(f'샘플레이트가 다릅니다: {msg.sample_rate} (기대 {self.rate})')
        data = msg.data if isinstance(msg.data, array.array) else array.array('h', msg.data)
        self._queue.put((self._generation, data.tobytes()))

    def _on_stop(self, _msg: Empty) -> None:
        self._generation += 1
        while not self._queue.empty():
            try:
                self._queue.get_nowait()
            except queue.Empty:
                break
        self._close(kill=True)
        self.get_logger().info('재생 중단')

    def _open(self) -> None:
        if self._proc is None or self._proc.poll() is not None:
            self._proc = subprocess.Popen(aplay_cmd(self.device, self.rate),
                                          stdin=subprocess.PIPE, stderr=subprocess.PIPE)
            self._bytes = 0

    def _close(self, kill: bool = False) -> None:
        with self._lock:
            p, self._proc = self._proc, None
        if p is None:
            return
        try:
            if kill:
                p.kill()
            else:
                p.stdin.close()
                p.wait(timeout=5.0)
                err = p.stderr.read().decode(errors='ignore').strip() if p.stderr else ''
                secs = getattr(self, '_bytes', 0) / 2 / self.rate
                if p.returncode != 0 or err:
                    self.get_logger().error(f'aplay 오류 (코드 {p.returncode}): {err[-300:]}')
                else:
                    self.get_logger().info(f'재생 완료 {secs:.1f}초')
        except Exception as e:
            self.get_logger().error(f'aplay 종료 오류: {e!r}')
            p.kill()

    def _play_loop(self) -> None:
        last = 0.0
        while rclpy.ok():
            try:
                gen, data = self._queue.get(timeout=0.05)
            except queue.Empty:
                if self._playing and time.monotonic() - last > 0.15:
                    self._close()  # aplay가 남은 소리를 다 재생할 때까지 기다린다
                    time.sleep(TAIL)
                    if self._queue.empty():
                        self._set_playing(False)
                continue
            if gen != self._generation:
                continue
            if not self._playing:
                self._set_playing(True)
            try:
                with self._lock:
                    self._open()
                    proc = self._proc
                proc.stdin.write(data)
                proc.stdin.flush()
                self._bytes += len(data)
            except (BrokenPipeError, AttributeError, OSError) as e:
                self.get_logger().error(f'aplay에 쓰기 실패: {e!r}')
                self._close()
            last = time.monotonic()


def main(args=None) -> None:
    rclpy.init(args=args)
    node = AudioPlayerNode()
    executor = MultiThreadedExecutor()
    executor.add_node(node)
    try:
        executor.spin()
    except KeyboardInterrupt:
        pass
    finally:
        node._close(kill=True)
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
