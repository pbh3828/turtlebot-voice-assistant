"""스피커폰 마이크를 16kHz 모노로 녹음해 /audio/mic로 발행한다 (05 2.1)."""
import rclpy
from rclpy.node import Node


class AudioCaptureNode(Node):
    def __init__(self) -> None:
        super().__init__('audio_capture')
        self.declare_parameter('device', 'M1A')
        self.declare_parameter('sample_rate', 16000)
        self.declare_parameter('chunk', 512)
        # TODO(05 2.1): sounddevice 입력 스트림, 큐, 10ms 발행 타이머, 5초 재연결
        self.get_logger().info('audio_capture 시작 (뼈대)')


def main(args=None) -> None:
    rclpy.init(args=args)
    node = AudioCaptureNode()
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
