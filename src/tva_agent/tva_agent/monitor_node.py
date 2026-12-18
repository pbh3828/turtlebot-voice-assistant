"""PC 모니터링 웹 화면 http://localhost:8080 (06 5장, 07 9장)."""
import rclpy
from rclpy.node import Node


class MonitorNode(Node):
    def __init__(self) -> None:
        super().__init__('monitor')
        self.declare_parameter('port', 8080)
        # TODO(07 9장): /api/snapshot, /ws, /api/command, /api/stop
        self.get_logger().info('monitor 시작 (뼈대)')


def main(args=None) -> None:
    rclpy.init(args=args)
    node = MonitorNode()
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
