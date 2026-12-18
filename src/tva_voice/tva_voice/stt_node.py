"""발화 오디오를 한국어 텍스트로 변환해 /voice_command로 발행한다 (05 3.4)."""
import rclpy
from rclpy.node import Node


class SttNode(Node):
    def __init__(self) -> None:
        super().__init__('stt')
        self.declare_parameter('model', 'medium')
        self.declare_parameter('compute_type', 'int8_float16')
        # TODO(05 3.4): faster-whisper, 실패 판단, 호출어 제거
        self.get_logger().info('stt 시작 (뼈대)')


def main(args=None) -> None:
    rclpy.init(args=args)
    node = SttNode()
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
