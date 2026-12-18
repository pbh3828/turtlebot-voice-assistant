"""PC에서 실행: 음성 처리, 사람 인식, 에이전트, 모니터링 화면 (03 9장).

Nav2는 지도가 준비된 뒤(08 지도) 이 파일에 추가한다.
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    cfg = os.path.join(get_package_share_directory('tva_bringup'), 'config')
    places = os.path.join(cfg, 'places.yaml')
    return LaunchDescription([
        Node(package='tva_voice', executable='keyword_node', name='keyword',
             parameters=[os.path.join(cfg, 'voice.yaml')], output='screen'),
        Node(package='tva_voice', executable='stt_node', name='stt',
             parameters=[os.path.join(cfg, 'voice.yaml')], output='screen'),
        Node(package='tva_voice', executable='tts_node', name='tts',
             parameters=[os.path.join(cfg, 'voice.yaml')], output='screen'),
        Node(package='tva_vision', executable='person_detector_node', name='person_detector',
             parameters=[os.path.join(cfg, 'vision.yaml')], output='screen'),
        Node(package='tva_agent', executable='agent_node', name='claude_agent',
             parameters=[os.path.join(cfg, 'agent.yaml'), {'places_file': places}], output='screen'),
        Node(package='tva_agent', executable='monitor_node', name='monitor', output='screen'),
    ])
