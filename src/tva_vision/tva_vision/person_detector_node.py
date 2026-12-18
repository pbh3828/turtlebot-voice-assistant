"""켜져 있을 때만 사람을 찾아 방향·거리를 /person/detections로 발행한다 (05 4.1)."""
import rclpy
from rclpy.node import Node


class PersonDetectorNode(Node):
    def __init__(self) -> None:
        super().__init__('person_detector')
        self.declare_parameter('hfov_deg', 62.2)
        self.declare_parameter('rotate_180', True)
        self.declare_parameter('conf', 0.5)
        # TODO(05 4.1): /person_detector/enable 서비스, 이미지·스캔 구독, YOLO person 검출
        self.get_logger().info('person_detector 시작 (뼈대)')


def main(args=None) -> None:
    rclpy.init(args=args)
    node = PersonDetectorNode()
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
