"""PC 웹 서버 http://PC주소:8080 (06 5장, 07 9장).

1단계: 자체 캘린더 화면과 일정 API.
  GET    /, /calendar           캘린더 화면
  GET    /api/events?from=&to=  일정 목록 (YYYY-MM-DD, 포함)
  POST   /api/events            일정 추가  {"title","date","time"|null,"notify","memo"}
  PUT    /api/events/<id>       일정 수정
  DELETE /api/events/<id>       일정 삭제
모니터링(/api/snapshot, /ws, /api/command, /api/stop)은 7.1에서 붙인다.
집 Wi-Fi 안에서만 쓰는 것을 전제로 로그인은 없다.
"""
import json
import threading
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from .events import EventError, EventStore
from .web_calendar import PAGE


def make_handler(store: EventStore, log=print):
    class Handler(BaseHTTPRequestHandler):
        server_version = 'TurtleCalendar/1.0'

        def log_message(self, fmt, *args):  # 기본 접근 로그는 끈다
            pass

        def _send(self, code: int, body, ctype='application/json; charset=utf-8'):
            data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode('utf-8')
            self.send_response(code)
            self.send_header('Content-Type', ctype)
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(data)

        def _body(self) -> dict:
            n = int(self.headers.get('Content-Length') or 0)
            if n > 100_000:
                raise EventError('요청이 너무 큼')
            raw = self.rfile.read(n) if n else b'{}'
            try:
                data = json.loads(raw.decode('utf-8'))
            except (UnicodeDecodeError, json.JSONDecodeError) as e:
                raise EventError('JSON 형식이 아님') from e
            if not isinstance(data, dict):
                raise EventError('JSON 객체가 필요함')
            return data

        def _event_id(self, path: str) -> int:
            try:
                return int(path.rsplit('/', 1)[1])
            except (IndexError, ValueError) as e:
                raise EventError('일정 번호가 필요함') from e

        def do_GET(self):
            url = urlparse(self.path)
            if url.path in ('/', '/calendar'):
                return self._send(200, PAGE.encode('utf-8'), 'text/html; charset=utf-8')
            if url.path == '/api/events':
                q = parse_qs(url.query)
                today = date.today()
                start = q.get('from', [(today - timedelta(days=7)).isoformat()])[0]
                end = q.get('to', [(today + timedelta(days=42)).isoformat()])[0]
                try:
                    return self._send(200, {'events': store.between(start, end)})
                except EventError as e:
                    return self._send(400, {'error': str(e)})
            return self._send(404, {'error': '없는 주소'})

        def do_POST(self):
            if urlparse(self.path).path != '/api/events':
                return self._send(404, {'error': '없는 주소'})
            try:
                ev = store.add(self._body())
                log(f'웹에서 일정 추가: {ev["date"]} {ev.get("time") or "종일"} {ev["title"]}')
                return self._send(201, ev)
            except EventError as e:
                return self._send(400, {'error': str(e)})

        def do_PUT(self):
            path = urlparse(self.path).path
            if not path.startswith('/api/events/'):
                return self._send(404, {'error': '없는 주소'})
            try:
                return self._send(200, store.update(self._event_id(path), self._body()))
            except EventError as e:
                return self._send(400, {'error': str(e)})

        def do_DELETE(self):
            path = urlparse(self.path).path
            if not path.startswith('/api/events/'):
                return self._send(404, {'error': '없는 주소'})
            try:
                return self._send(200, store.delete(self._event_id(path)))
            except EventError as e:
                return self._send(404, {'error': str(e)})
    return Handler


def serve(port: int = 8080, store: EventStore = None, log=print) -> ThreadingHTTPServer:
    httpd = ThreadingHTTPServer(('0.0.0.0', port), make_handler(store or EventStore(), log))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def main(args=None) -> None:
    import rclpy
    from rclpy.node import Node

    class MonitorNode(Node):
        def __init__(self) -> None:
            super().__init__('monitor')
            self.declare_parameter('port', 8080)
            port = int(self.get_parameter('port').value)
            self.httpd = serve(port, log=self.get_logger().info)
            self.get_logger().info(f'웹 캘린더: http://localhost:{port} (같은 Wi-Fi에서는 http://PC주소:{port})')

    rclpy.init(args=args)
    node = MonitorNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.httpd.shutdown()
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
