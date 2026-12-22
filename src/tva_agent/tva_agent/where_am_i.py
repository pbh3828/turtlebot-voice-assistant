"""지금 로봇 위치를 places.yaml 한 줄 형태로 찍는다 (10_경유점 측정용).

    ros2 run tva_agent where_am_i 책상 자리

Nav2(AMCL)가 켜져 있고 RViz에서 2D Pose Estimate로 위치를 맞춘 상태여야 한다.
"""
import math
import sys

import rclpy
from geometry_msgs.msg import PoseWithCovarianceStamped
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy


def yaw_from_quaternion(q) -> float:
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))


def main(args=None) -> None:
    name = ' '.join(a for a in sys.argv[1:] if not a.startswith('--')) or '장소이름'
    rclpy.init(args=args)
    node = Node('where_am_i')
    got = {}
    qos = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE,
                     durability=DurabilityPolicy.TRANSIENT_LOCAL)
    node.create_subscription(PoseWithCovarianceStamped, 'amcl_pose', lambda m: got.setdefault('m', m), qos)
    deadline = node.get_clock().now().nanoseconds + 5_000_000_000
    while rclpy.ok() and 'm' not in got and node.get_clock().now().nanoseconds < deadline:
        rclpy.spin_once(node, timeout_sec=0.2)
    if 'm' not in got:
        print('위치를 못 받았어요. Nav2가 켜져 있고 RViz에서 2D Pose Estimate를 했는지 확인하세요.')
    else:
        p = got['m'].pose.pose
        yaw = yaw_from_quaternion(p.orientation)
        cov = got['m'].pose.covariance
        spread = math.sqrt(max(cov[0], 0) + max(cov[7], 0))
        print(f'  {name}: {{x: {p.position.x:.2f}, y: {p.position.y:.2f}, yaw: {yaw:.2f}, user_spot: true}}')
        print(f'  (방향 {math.degrees(yaw):.0f}도, 위치 불확실성 약 {spread * 100:.0f}cm'
              + (' - 크면 제자리에서 한 바퀴 돌린 뒤 다시 재세요)' if spread > 0.15 else ')'))
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
