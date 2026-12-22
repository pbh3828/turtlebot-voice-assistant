# ROS 2 패키지 (ROS 2 Humble, Ubuntu 22.04)

| 패키지 | 실행 위치 | 내용 | 상태 |
| --- | --- | --- | --- |
| `tva_interfaces` | 로봇, PC | 메시지 (AudioChunk, Person, PersonArray) | 완료 |
| `tva_audio` | 로봇 | audio_capture_node, audio_player_node | 뼈대 |
| `tva_voice` | PC | keyword_node, stt_node, tts_node, text_match | 뼈대 (text_match 구현·시험 완료) |
| `tva_vision` | PC | person_detector_node, geometry | 뼈대 (geometry 구현·시험 완료) |
| `tva_agent` | PC | agent_node, monitor_node, 도구, 스케줄러 | agent_node 동작 (Claude 호출, 시간·타이머·메모 도구, 타이머 알림, 정지). 이동·카메라·리마인더 예정 |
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

## 준비 (PC)

```bash
sudo apt install -y python3-pip python3-colcon-common-extensions
pip3 install --user anthropic brotli    # brotli는 Ubuntu 22.04 기본 버전과 충돌해서 같이 올림
```

`~/.tva/.env`에 `ANTHROPIC_API_KEY`와 `CLAUDE_MODEL`(기본 `claude-haiku-5-5`)을 넣는다.

## 에이전트만 텍스트로 시험

```bash
# 터미널 1
ros2 run tva_agent agent_node
# 터미널 2
ros2 topic echo /voice_reply
# 터미널 3
ros2 topic pub --once /voice_command std_msgs/String "data: '지금 몇 시야?'"
ros2 topic pub --once /voice_command std_msgs/String "data: '1분 타이머 맞춰줘'"
ros2 topic pub --once /voice_command std_msgs/String "data: '우유 사기 메모해줘'"
ros2 topic pub --once /voice/stop std_msgs/Empty "{}"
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

### 리마인더 시험 (5.3)
```bash
ros2 topic pub --once /voice_command std_msgs/String "data: '2분 뒤 시각에 물 마시라고 알려줘'"
ros2 topic pub --once /voice_command std_msgs/String "data: '리마인더 뭐 있어?'"
```
리마인더는 `~/.tva/data/reminders.json`에 저장돼서 에이전트를 껐다 켜도 남아요.
꺼져 있는 동안 시각이 지난 리마인더는 다시 켰을 때 "놓친 알림이 있어요."로 알려 줘요.

## 음성 대화 (4.1~4.4)

로봇 스피커폰 마이크 → PC(호출어·음성 인식·Claude·음성 합성) → 로봇 스피커폰 스피커

### 로봇 (라즈베리파이)
```bash
cd ~ && git clone -b develop https://github.com/pbh3828/turtlebot-voice-assistant.git
cd ~/turtlebot-voice-assistant
colcon build --symlink-install --packages-select tva_interfaces tva_audio tva_bringup
source install/setup.bash
ros2 launch tva_bringup robot_audio.launch.py
```
스피커 소리가 안 나면 음량을 확인한다. 처음에는 `PCM`이 0%였다.
```bash
amixer -c M1A                     # Mono: Playback 0 [0%] 이면 음량 0
amixer -c M1A set PCM 30% unmute  # 30%가 적당했음
sudo alsactl store                # 재부팅 후에도 유지
```

### PC (처음 한 번 설치)
```bash
pip3 install --user "numpy<2" faster-whisper edge-tts gTTS nvidia-cublas-cu12 "nvidia-cudnn-cu12==9.*"
```
`numpy<2`는 ROS 2 Humble 패키지가 numpy 1 버전으로 만들어져 있어서 붙인다.

### PC 실행
```bash
cd ~/turtlebot-voice-assistant/turtlebot-voice-assistant
git pull && colcon build --symlink-install && source install/setup.bash
ros2 launch tva_bringup pc_voice.launch.py
```
처음 실행하면 Whisper 모델(small 약 0.5GB, medium 약 1.5GB)을 내려받느라 몇 분 걸린다.
"터틀아 지금 몇 시야"처럼 한 번에 말하거나, "터틀아" → 삑 소리 → 명령 순서로 말한다.

## 웹 캘린더 (Google Calendar 대신)

`pc_voice.launch.py`를 실행하면 웹 캘린더(`monitor_node`)도 같이 뜬다.

- PC에서: http://localhost:8080
- 휴대폰(같은 집 Wi-Fi): http://192.168.200.190:8080
- 말로: "터틀아, 오늘 일정 뭐 있어?", "터틀아, 내일 오후 3시에 치과 일정 넣어줘"
- 시각이 있는 일정은 기본 10분 전에 터틀이 말로 알려준다
- 일정 파일: `~/.tva/data/events.json` (로그인 없음, 집 Wi-Fi 안에서만 사용)

## 날씨 (기상청 단기예보)

`~/.tva/.env`에 `KMA_SERVICE_KEY=`(공공데이터포털 Decoding 키)를 넣고 확인한다.
```bash
ros2 run tva_agent weather_check
```
`SERVICE_KEY_IS_NOT_REGISTERED`면 승인 후 1시간쯤 기다린다. 말로는 "터틀아, 오늘 날씨 어때?", "터틀아, 오늘 브리핑해줘".
