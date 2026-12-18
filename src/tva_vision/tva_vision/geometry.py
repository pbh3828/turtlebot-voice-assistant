"""사람 방향·거리·접근 목표 계산 (05 4.2). ROS 메시지 대신 단순 값만 다룬다."""
import math
from dataclasses import dataclass
from statistics import median
from typing import Optional, Sequence


@dataclass
class Pose2D:
    x: float
    y: float
    yaw: float


def bearing_from_box(cx: float, width: int, hfov_rad: float, rotated_180: bool = False) -> float:
    """박스 중심 가로 위치로 로봇 기준 각도(rad, 왼쪽 +)를 구한다.

    rotated_180: 영상을 180° 돌리기 전 좌표를 넣었으면 True (좌우가 뒤집혀 있음).
    """
    if rotated_180:
        cx = width - cx
    return -((cx / width) - 0.5) * hfov_rad


def range_at(ranges: Sequence[float], angle_min: float, angle_increment: float,
             bearing: float, window_rad: float = math.radians(3),
             range_min: float = 0.12, range_max: float = 3.5) -> Optional[float]:
    """LaserScan 값에서 bearing ±window 안의 유효 거리 중앙값. 없으면 None."""
    n = len(ranges)
    if n == 0 or angle_increment == 0:
        return None
    vals = []
    steps = int(math.ceil(window_rad / abs(angle_increment)))
    center = (bearing - angle_min) / angle_increment
    for k in range(-steps, steps + 1):
        i = int(round(center)) + k
        i %= n  # 360° 스캔은 한 바퀴 돌아온다
        r = ranges[i]
        if r is not None and math.isfinite(r) and range_min <= r <= range_max:
            vals.append(r)
    return median(vals) if vals else None


def approach_goal(robot: Pose2D, bearing: float, distance: float, keep: float = 1.0) -> Pose2D:
    """사람 앞 keep(m) 지점, 사람을 바라보는 방향."""
    d = max(distance - keep, 0.0)
    heading = robot.yaw + bearing
    return Pose2D(robot.x + d * math.cos(heading),
                  robot.y + d * math.sin(heading),
                  math.atan2(math.sin(heading), math.cos(heading)))
