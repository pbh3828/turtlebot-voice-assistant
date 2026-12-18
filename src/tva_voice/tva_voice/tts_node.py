"""/voice_reply 텍스트를 음성으로 바꿔 로봇으로 보낸다 (05 3.5)."""
import rclpy
from rclpy.node import Node


class TtsNode(Node):
    def __init__(self) -> None:
        super().__init__('tts')
        # TODO(05 3.5): MeloTTS 한국어, 고정 문구 캐시, 효과음, /voice/stop 시 취소
        self.get_logger().info('tts 시작 (뼈대)')


def main(args=None) -> None:
    rclpy.init(args=args)
    node = TtsNode()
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
