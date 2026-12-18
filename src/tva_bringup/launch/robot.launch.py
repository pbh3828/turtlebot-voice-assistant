"""로봇(라즈베리파이)에서 실행: TurtleBot3 bringup + 카메라 + 오디오 (03 9장)."""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node


def generate_launch_description():
    cfg = os.path.join(get_package_share_directory('tva_bringup'), 'config')
    tb3 = os.path.join(get_package_share_directory('turtlebot3_bringup'), 'launch', 'robot.launch.py')
    return LaunchDescription([
        IncludeLaunchDescription(PythonLaunchDescriptionSource(tb3)),
        Node(package='camera_ros', executable='camera_node', name='camera',
             parameters=[os.path.join(cfg, 'camera.yaml')], output='screen'),
        Node(package='tva_audio', executable='audio_capture_node', name='audio_capture',
             parameters=[os.path.join(cfg, 'audio.yaml')], output='screen'),
        Node(package='tva_audio', executable='audio_player_node', name='audio_player',
             parameters=[os.path.join(cfg, 'audio.yaml')], output='screen'),
    ])
