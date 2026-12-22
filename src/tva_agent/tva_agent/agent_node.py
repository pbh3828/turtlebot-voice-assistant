"""Claude 에이전트 노드 (05 5.2).

입력:  /voice_command (std_msgs/String), /voice/stop (std_msgs/Empty)
출력:  /voice_reply (std_msgs/String), /agent/state (std_msgs/String), /agent/log (std_msgs/String, JSON)

5.1~5.3 단계: Claude 호출, 시간·타이머·메모·리마인더 도구, 알림, 놓친 알림, 정지.
이동·카메라·배터리는 다음 단계에서 붙인다. 리마인더 60초 전 출발은 이동(5.4)과 함께 붙인다.
"""
import json
import threading
import time

import rclpy
from rclpy.callback_groups import MutuallyExclusiveCallbackGroup
from rclpy.executors import MultiThreadedExecutor
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from std_msgs.msg import Empty, String

from .claude_client import ClaudeClient, ClaudeUnavailable
from .env import load_env
from .prompts import build_system_prompt
from .places import load_place_names
from .scheduler import Scheduler, alarm_sentence, missed_sentence
from .state import AgentState, StateHolder
from .stores import Stores
from .timeutil import now_kst
from .events import EventStore, notify_sentence
from .kma import KmaWeather
from .tools import calendar_tools, memo_tools, reminder_tools, time_tools, weather_tools
from .tools.context import ToolContext
from .tools.registry import ToolRegistry

# 고정 발화 문구 (06 2.4)
VR_STOPPED = '멈췄어요.'
VR_MOVING = '지금 이동 중이에요. 멈추려면 멈춰라고 말해 주세요.'
VR_OFFLINE = '지금은 생각을 할 수 없어요. 인터넷을 확인해 주세요.'
VR_NO_KEY = 'Claude API 키가 없어서 생각을 할 수 없어요.'


class AgentNode(Node):
    def __init__(self) -> None:
        super().__init__('claude_agent')
        p = self.declare_parameter
        p('model', 'claude-haiku-5-5')
        p('max_tool_rounds', 8)
        p('history_turns', 10)
        p('api_timeout', 10.0)
        p('places_file', '')
        p('weather_nx', 59)
        p('weather_ny', 127)
        g = lambda n: self.get_parameter(n).value  # noqa: E731

        names = load_env()
        self.get_logger().info(f'~/.tva/.env에서 읽은 항목: {", ".join(names) or "없음"}')
        import os
        model = os.environ.get('CLAUDE_MODEL') or g('model')

        state_qos = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE,
                               durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.reply_pub = self.create_publisher(String, 'voice_reply', 10)
        self.state_pub = self.create_publisher(String, 'agent/state', state_qos)
        self.log_pub = self.create_publisher(String, 'agent/log', 50)

        self.state = StateHolder(on_change=lambda s: self.state_pub.publish(String(data=s.value)))
        self.state_pub.publish(String(data=AgentState.IDLE.value))
        self.cancel_event = threading.Event()

        self.places = load_place_names(g('places_file'))
        self.get_logger().info(f'등록 장소: {", ".join(self.places) or "없음"}')
        stores = Stores()
        self.scheduler = Scheduler(store=stores.reminders)
        self.registry = ToolRegistry(logger=self.get_logger())
        ctx = ToolContext(stores=stores, scheduler=self.scheduler)
        time_tools.register(self.registry, ctx)
        memo_tools.register(self.registry, ctx)
        reminder_tools.register(self.registry, ctx, self.places)
        self.events = EventStore()
        calendar_tools.register(self.registry, ctx, self.events)
        weather_tools.register(self.registry, ctx, KmaWeather(int(g('weather_nx')), int(g('weather_ny'))))
        self._notified = set()
        self._last_event_check = 0.0
        n = len(self.scheduler.list('reminder'))
        if n or self.scheduler.missed:
            self.get_logger().info(f'저장된 리마인더 {n}개 복원, 놓친 알림 {len(self.scheduler.missed)}개')

        self.claude = None
        if os.environ.get('ANTHROPIC_API_KEY'):
            self.claude = ClaudeClient(
                model=model, system_prompt=lambda: build_system_prompt(self.places),
                max_rounds=g('max_tool_rounds'), history_turns=g('history_turns'),
                timeout=g('api_timeout'))
        else:
            self.get_logger().error('ANTHROPIC_API_KEY가 없습니다. ~/.tva/.env를 확인하세요.')

        # 정지는 다른 작업에 막히지 않게 별도 콜백 그룹 (04 6장)
        self.create_subscription(Empty, 'voice/stop', self.on_stop, 10,
                                 callback_group=MutuallyExclusiveCallbackGroup())
        self.create_subscription(String, 'voice_command', self.on_command, 10,
                                 callback_group=MutuallyExclusiveCallbackGroup())
        self.create_timer(1.0, self.on_tick, callback_group=MutuallyExclusiveCallbackGroup())
        self._pending_alerts = []

        self.get_logger().info(f'claude_agent 준비 완료 (model={model}, 도구 {len(self.registry.schemas())}개)')

    # ------------------------------------------------------------------ 발화·로그
    def say(self, text: str) -> None:
        if not text:
            return
        self.reply_pub.publish(String(data=text))
        self.log('reply', text=text)

    def log(self, kind: str, **data) -> None:
        data.update(time=now_kst().isoformat(timespec='seconds'), type=kind)
        self.log_pub.publish(String(data=json.dumps(data, ensure_ascii=False)))
        self.get_logger().info(f'[{kind}] {data.get("text", data)}')

    # ------------------------------------------------------------------ 콜백
    def on_stop(self, _msg: Empty) -> None:
        self.cancel_event.set()
        self.state.set(AgentState.IDLE)
        self.log('stop')
        self.say(VR_STOPPED)

    def on_command(self, msg: String) -> None:
        text = msg.data.strip()
        if not text:
            return
        self.log('command', text=text)
        current = self.state.get()
        if self.state.is_moving():
            self.say(VR_MOVING)
            return
        if current != AgentState.IDLE:
            self.get_logger().info(f'{current.value} 중이라 명령을 버림: {text}')
            return
        self.state.set(AgentState.THINKING)
        self.cancel_event.clear()
        threading.Thread(target=self._worker, args=(text,), daemon=True).start()

    def _worker(self, text: str) -> None:
        try:
            if self.claude is None:
                self.say(VR_NO_KEY)
                return
            reply = self.claude.run(text, self.registry, on_speak=self.say, cancel=self.cancel_event)
            if not self.cancel_event.is_set():
                self.say(reply)
        except ClaudeUnavailable as e:
            self.log('error', text=str(e))
            self.say(VR_OFFLINE)
        except Exception as e:  # 노드가 죽지 않게
            self.get_logger().error(f'명령 처리 중 오류: {e!r}')
            self.log('error', text=repr(e))
        finally:
            if self.state.get() == AgentState.THINKING:
                self.state.set(AgentState.IDLE)

    def on_tick(self) -> None:
        missed = self.scheduler.take_missed()
        if missed:  # 시작 후 첫 tick에서 한 번 (06 VR-13)
            self._pending_alerts.append(missed_sentence(missed, now_kst().date()))
        self._pending_alerts.extend(alarm_sentence(a) for a in self.scheduler.pop_due())
        now_m = time.monotonic()
        if now_m - self._last_event_check >= 20.0:  # 캘린더 일정 알림 (파일은 20초마다 확인)
            self._last_event_check = now_m
            now = now_kst()
            try:
                for ev in self.events.due_notifications(now, self._notified):
                    self._pending_alerts.append(notify_sentence(ev, now))
            except Exception as e:
                self.get_logger().warn(f'일정 알림 확인 실패: {e!r}')
        if self._pending_alerts and self.state.get() == AgentState.IDLE:
            sentence = self._pending_alerts.pop(0)
            self.state.set(AgentState.ALERTING)
            self.say(sentence)
            self.state.set(AgentState.IDLE)


def main(args=None) -> None:
    rclpy.init(args=args)
    node = AgentNode()
    executor = MultiThreadedExecutor()
    executor.add_node(node)
    try:
        executor.spin()
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
