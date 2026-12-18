"""/audio/speaker 음성을 스피커폰으로 재생하고 /audio/playing을 발행한다 (05 2.2)."""
import rclpy
from rclpy.node import Node


class AudioPlayerNode(Node):
    def __init__(self) -> None:
        super().__init__('audio_player')
        self.declare_parameter('device', 'M1A')
        # TODO(05 2.2): 재생 큐, /voice/stop 시 즉시 중단, 재생 상태 발행
        self.get_logger().info('audio_player 시작 (뼈대)')


def main(args=None) -> None:
    rclpy.init(args=args)
    node = AudioPlayerNode()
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
