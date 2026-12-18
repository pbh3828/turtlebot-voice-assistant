"""로봇에서 실행: 스피커폰 마이크·스피커만 (음성 시험용)."""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    audio = os.path.join(get_package_share_directory('tva_bringup'), 'config', 'audio.yaml')
    return LaunchDescription([
        Node(package='tva_audio', executable='audio_capture_node', name='audio_capture',
             parameters=[audio], output='screen'),
        Node(package='tva_audio', executable='audio_player_node', name='audio_player',
             parameters=[audio], output='screen'),
    ])
