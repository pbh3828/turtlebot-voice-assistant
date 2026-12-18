"""호출어("터틀아")·정지어 감지, 호출어 뒤 발화 잘라내기 (05 3.3)."""
import rclpy
from rclpy.node import Node


class KeywordNode(Node):
    def __init__(self) -> None:
        super().__init__('keyword')
        # TODO(05 3.1, 3.3): VadSegmenter + 빠른 Whisper(small), /voice/wake·/voice/stop·/voice/utterance 발행
        self.get_logger().info('keyword 시작 (뼈대)')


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
