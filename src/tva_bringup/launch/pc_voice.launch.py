"""PC에서 실행: 음성 대화 (호출어·인식·합성·에이전트) + 웹 캘린더. 지도·카메라 없이 쓸 때."""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    cfg = os.path.join(get_package_share_directory('tva_bringup'), 'config')
    voice = os.path.join(cfg, 'voice.yaml')
    return LaunchDescription([
        Node(package='tva_voice', executable='keyword_node', name='keyword', parameters=[voice], output='screen'),
        Node(package='tva_voice', executable='stt_node', name='stt', parameters=[voice], output='screen'),
        Node(package='tva_voice', executable='tts_node', name='tts', parameters=[voice], output='screen'),
        Node(package='tva_agent', executable='agent_node', name='claude_agent',
             parameters=[os.path.join(cfg, 'agent.yaml'), {'places_file': os.path.join(cfg, 'places.yaml')}],
             output='screen'),
        Node(package='tva_agent', executable='monitor_node', name='monitor', output='screen'),
    ])
