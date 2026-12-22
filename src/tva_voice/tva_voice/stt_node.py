"""음성 인식 (05 3.4). /voice/utterance → Whisper medium → /voice_command"""
import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy
from std_msgs.msg import String
from tva_interfaces.msg import AudioChunk

from .keyword_node import to_numpy
from .text_match import find_wake, is_hallucination, normalize
from .whisper_engine import Whisper

VR_NOT_HEARD = '잘 못 들었어요. 다시 말씀해 주세요.'


class SttNode(Node):
    def __init__(self) -> None:
        super().__init__('stt')
        p = self.declare_parameter
        p('model', 'medium')
        p('compute_type', 'int8_float16')
        p('beam_size', 5)
        p('fail_no_speech', 0.6)
        p('fail_logprob', -1.0)
        p('wake_words', ['터틀아', '터틀', '터들아', '거틀아'])
        p('hotwords', '터틀아 브리핑 일정 메모 리마인더 타이머 날씨 캘린더')
        g = lambda n: self.get_parameter(n).value  # noqa: E731
        self.beam = int(g('beam_size'))
        self.fail_ns = float(g('fail_no_speech'))
        self.fail_lp = float(g('fail_logprob'))
        self.wake_words = list(g('wake_words'))
        self.hotwords = str(g('hotwords'))
        self.whisper = Whisper(g('model'), 'cuda', g('compute_type'), log=self.get_logger().info)
        self.cmd_pub = self.create_publisher(String, 'voice_command', 10)
        self.reply_pub = self.create_publisher(String, 'voice_reply', 10)
        self.create_subscription(AudioChunk, 'voice/utterance', self._on_utterance,
                                 QoSProfile(depth=5, reliability=ReliabilityPolicy.RELIABLE))
        self.get_logger().info('stt 준비 완료')

    def _on_utterance(self, msg: AudioChunk) -> None:
        audio = to_numpy(msg.data)
        r = self.whisper.transcribe(audio, beam_size=self.beam, hotwords=self.hotwords)
        self.get_logger().info(f'인식 ({len(audio) / 16000:.1f}초, logprob {r.avg_logprob:.2f}, '
                               f'no_speech {r.no_speech_prob:.2f}): {r.text}')
        if self._is_failed(r.text, r.avg_logprob, r.no_speech_prob):
            self.reply_pub.publish(String(data=VR_NOT_HEARD))
            return
        found, rest = find_wake(r.text, self.wake_words)
        command = rest if found else r.text
        if len(normalize(command)) < 2:
            return  # 호출어만 다시 들린 경우
        self.cmd_pub.publish(String(data=command))
        self.get_logger().info(f'→ /voice_command: {command}')

    def _is_failed(self, text: str, avg_logprob: float, no_speech_prob: float) -> bool:
        if is_hallucination(text):
            return True
        return no_speech_prob > self.fail_ns or avg_logprob < self.fail_lp


def main(args=None) -> None:
    rclpy.init(args=args)
    node = SttNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
