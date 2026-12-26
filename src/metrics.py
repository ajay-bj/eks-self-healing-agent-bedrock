"""Health and Prometheus metrics endpoints, with no extra dependencies.

GET /healthz  -> 200 while the watch loop is alive, 503 if it has stalled
GET /metrics  -> Prometheus text format
"""

import threading
import time
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Metrics:
    def __init__(self, stale_after_seconds: int):
        self.stale_after = stale_after_seconds
        self._lock = threading.Lock()
        self._incidents: Counter = Counter()
        self._gauges: dict[str, float] = {}
        self._last_beat = time.time()

    def heartbeat(self) -> None:
        self._last_beat = time.time()

    def alive(self) -> bool:
        return time.time() - self._last_beat < self.stale_after

    def incident(self, reason: str, action: str, result: str) -> None:
        with self._lock:
            self._incidents[(reason, action, result)] += 1

    def gauge(self, name: str, value: float) -> None:
        with self._lock:
            self._gauges[name] = value

    def render(self) -> str:
        lines = [
            "# HELP self_healing_incidents_total Incidents handled, by reason, action and result.",
            "# TYPE self_healing_incidents_total counter",
        ]
        with self._lock:
            for (reason, action, result), count in sorted(self._incidents.items()):
                lines.append(
                    f'self_healing_incidents_total{{reason="{reason}",action="{action}",'
                    f'result="{result}"}} {count}'
                )
            for name, value in sorted(self._gauges.items()):
                lines.append(f"# TYPE self_healing_{name} gauge")
                lines.append(f"self_healing_{name} {value}")
        lines.append("# TYPE self_healing_last_loop_timestamp_seconds gauge")
        lines.append(f"self_healing_last_loop_timestamp_seconds {self._last_beat:.0f}")
        return "\n".join(lines) + "\n"


def serve(metrics: Metrics, port: int) -> None:
    class Handler(BaseHTTPRequestHandler):
        def _reply(self, code: int, body: str, content_type: str = "text/plain") -> None:
            data = body.encode()
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path == "/healthz":
                ok = metrics.alive()
                self._reply(200 if ok else 503, "ok\n" if ok else "watch loop stalled\n")
            elif self.path == "/metrics":
                self._reply(200, metrics.render(), "text/plain; version=0.0.4")
            else:
                self._reply(404, "not found\n")

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
