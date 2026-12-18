# ROS 2 패키지 (ROS 2 Humble, Ubuntu 22.04)

| 패키지 | 실행 위치 | 내용 | 상태 |
| --- | --- | --- | --- |
| `tva_interfaces` | 로봇, PC | 메시지 (AudioChunk, Person, PersonArray) | 완료 |
| `tva_audio` | 로봇 | audio_capture_node, audio_player_node | 뼈대 |
| `tva_voice` | PC | keyword_node, stt_node, tts_node, text_match | 뼈대 (text_match 구현·시험 완료) |
| `tva_vision` | PC | person_detector_node, geometry | 뼈대 (geometry 구현·시험 완료) |
| `tva_agent` | PC | agent_node, monitor_node, 도구, 스케줄러 | 뼈대 (state, stores, battery, registry 구현·시험 완료) |
| `tva_bringup` | 로봇, PC | launch, config, maps, sounds, systemd | 설정값 채움 |

설계는 `04_소프트웨어설계서`, `05_상세설계명세서`, `07_인터페이스명세서`를 따른다. 코드의 `TODO(05 x.x)`는 구현할 절을 가리킨다.

## 빌드

저장소 최상위 폴더가 colcon 작업 공간이다.

```bash
# PC
cd ~/turtlebot-voice-assistant
colcon build --symlink-install
source install/setup.bash

# 로봇 (필요한 패키지만)
cd ~/turtlebot-voice-assistant
colcon build --symlink-install --packages-select tva_interfaces tva_audio tva_bringup
source install/setup.bash
```

`~/.bashrc`에 작업 공간을 추가할 때는 `/opt/ros/humble`, `turtlebot3_ws` 다음 줄에 둔다.

```bash
source ~/turtlebot-voice-assistant/install/setup.bash
```

## 실행

```bash
# 로봇: TurtleBot3 bringup + 카메라 + 오디오
ros2 launch tva_bringup robot.launch.py

# PC: 음성, 사람 인식, 에이전트, 모니터링 화면
ros2 launch tva_bringup pc.launch.py
```

## 단위 시험 (ROS 없이 실행 가능)

```bash
cd src/tva_voice && python3 -m pytest test
cd src/tva_vision && python3 -m pytest test
cd src/tva_agent && python3 -m pytest test
```
