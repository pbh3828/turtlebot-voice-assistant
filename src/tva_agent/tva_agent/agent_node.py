"""명령을 받아 Claude API(tool use)로 처리하고 /voice_reply로 대답한다 (05 5.2)."""
import rclpy
from rclpy.node import Node


class AgentNode(Node):
    def __init__(self) -> None:
        super().__init__('claude_agent')
        self.declare_parameter('model', 'claude-sonnet-5-5')
        self.declare_parameter('places_file', '')
        # TODO(05 5.2~5.10): 상태, ClaudeClient, ToolRegistry, Scheduler, Navigation, UserFinder, BatteryMonitor
        self.get_logger().info('claude_agent 시작 (뼈대)')


def main(args=None) -> None:
    rclpy.init(args=args)
    node = AgentNode()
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
