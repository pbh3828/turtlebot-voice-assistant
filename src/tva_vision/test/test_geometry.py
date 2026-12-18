import math

from tva_vision.geometry import Pose2D, approach_goal, bearing_from_box, range_at


def test_bearing_center_is_zero():
    assert bearing_from_box(320, 640, math.radians(62.2)) == 0


def test_bearing_left_positive():
    assert bearing_from_box(0, 640, math.radians(62.2)) > 0


def test_bearing_rotated_flips_side():
    hf = math.radians(62.2)
    assert math.isclose(bearing_from_box(100, 640, hf, rotated_180=True),
                        -bearing_from_box(100, 640, hf))


def test_range_at_median_and_wrap():
    ranges = [1.0] * 360
    ranges[0] = 2.0
    ranges[359] = 2.0
    ranges[1] = 2.0
    r = range_at(ranges, 0.0, math.radians(1), 0.0, window_rad=math.radians(1))
    assert r == 2.0


def test_range_at_none_when_invalid():
    assert range_at([float('inf')] * 360, 0.0, math.radians(1), 0.0) is None


def test_approach_goal_stops_one_meter_short():
    g = approach_goal(Pose2D(0, 0, 0), 0.0, 3.0, keep=1.0)
    assert math.isclose(g.x, 2.0) and math.isclose(g.y, 0.0) and math.isclose(g.yaw, 0.0)


def test_approach_goal_never_backwards():
    g = approach_goal(Pose2D(1, 1, 0), 0.0, 0.5)
    assert (g.x, g.y) == (1, 1)
