"""스피커폰 마이크를 16kHz 모노로 녹음해 /audio/mic로 발행한다 (05 2.1).

arecord를 자식 프로세스로 띄워 표준 출력의 PCM을 chunk 샘플씩 읽는다.
장치가 빠지거나 arecord가 끝나면 5초마다 다시 연다.
"""
import array
import subprocess
import threading
import time

import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy
from tva_interfaces.msg import AudioChunk

from .alsa import alsa_device, arecord_cmd


class AudioCaptureNode(Node):
    def __init__(self) -> None:
        super().__init__('audio_capture')
        self.declare_parameter('device', 'M1A')
        self.declare_parameter('sample_rate', 16000)
        self.declare_parameter('chunk', 512)
        self.device = self.get_parameter('device').value
        self.rate = int(self.get_parameter('sample_rate').value)
        self.chunk = int(self.get_parameter('chunk').value)

        qos = QoSProfile(depth=50, reliability=ReliabilityPolicy.BEST_EFFORT)
        self.pub = self.create_publisher(AudioChunk, 'audio/mic', qos)
        self._proc = None
        self._running = True
        threading.Thread(target=self._loop, daemon=True).start()
        self.get_logger().info(f'audio_capture 시작: {alsa_device(self.device)}, {self.rate}Hz, {self.chunk}샘플')

    def _loop(self) -> None:
        nbytes = self.chunk * 2
        while self._running and rclpy.ok():
            try:
                self._proc = subprocess.Popen(arecord_cmd(self.device, self.rate),
                                              stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            except FileNotFoundError:
                self.get_logger().error('arecord가 없습니다: sudo apt install alsa-utils')
                return
            self.get_logger().info('마이크 열림')
            while self._running:
                data = self._proc.stdout.read(nbytes)
                if len(data) < nbytes:
                    break
                msg = AudioChunk()
                msg.header.stamp = self.get_clock().now().to_msg()
                msg.sample_rate = self.rate
                msg.channels = 1
                msg.data = array.array('h', data)
                msg.is_final = False
                self.pub.publish(msg)
            err = b''
            if self._proc.poll() is not None and self._proc.stderr:
                err = self._proc.stderr.read()[-300:]
            self._stop_proc()
            if self._running:
                self.get_logger().warn(f'마이크가 끊겼습니다. 5초 뒤 다시 엽니다. {err.decode(errors="ignore").strip()}')
                time.sleep(5.0)

    def _stop_proc(self) -> None:
        if self._proc and self._proc.poll() is None:
            self._proc.terminate()
            try:
                self._proc.wait(timeout=1.0)
            except subprocess.TimeoutExpired:
                self._proc.kill()
        self._proc = None

    def shutdown(self) -> None:
        self._running = False
        self._stop_proc()


def main(args=None) -> None:
    rclpy.init(args=args)
    node = AudioCaptureNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.shutdown()
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
