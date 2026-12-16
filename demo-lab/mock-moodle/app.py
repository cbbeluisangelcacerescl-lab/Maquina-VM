"""Simulador ligero de Moodle UNIFRANZ para pruebas y demostracion en vivo."""

import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

STATE_LOCK = threading.Lock()
CHAOS_STATE = {
    "mode": "normal",  # normal | slow | down
    "delay_seconds": 0.0,
}

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <title>Moodle UNIFRANZ (Demo)</title>
</head>
<body>
  <header><h1>Campus Virtual Moodle - UNIFRANZ</h1></header>
  <main>
    <p>Entorno de simulacion academica para monitoreo sintetico Zabbix 7.0 LTS.</p>
    <form action="/login/index.php" method="post">
      <input type="text" name="username" placeholder="Codigo estudiantil" />
      <input type="password" name="password" placeholder="Contrasena" />
      <button type="submit">Ingresar</button>
    </form>
  </main>
</body>
</html>
"""


class MoodleMockHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        return  # Mantener logs limpios

    def _send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _apply_chaos(self) -> bool:
        with STATE_LOCK:
            mode = CHAOS_STATE["mode"]
            delay = CHAOS_STATE["delay_seconds"]
        if mode == "slow" and delay > 0:
            time.sleep(delay)
        if mode == "down":
            self._send_json(
                503,
                {
                    "service": "demo-moodle",
                    "status": "unavailable",
                    "detail": "Fallo simulado para prueba de monitoreo UNIFRANZ",
                },
            )
            return False
        return True

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/admin/chaos":
            with STATE_LOCK:
                self._send_json(200, dict(CHAOS_STATE))
            return

        if not self._apply_chaos():
            return

        if parsed.path == "/health":
            with STATE_LOCK:
                mode = CHAOS_STATE["mode"]
            self._send_json(200, {"service": "demo-moodle", "status": "ok", "mode": mode})
            return

        if parsed.path in ("/", "/login/index.php"):
            body = HTML_TEMPLATE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        self._send_json(404, {"error": "not_found", "path": parsed.path})

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/admin/chaos":
            params = parse_qs(parsed.query)
            mode = params.get("mode", ["normal"])[0]
            delay = float(params.get("delay", ["4.0"])[0]) if mode == "slow" else 0.0
            if mode not in ("normal", "slow", "down"):
                self._send_json(400, {"error": "mode must be normal, slow, or down"})
                return
            with STATE_LOCK:
                CHAOS_STATE["mode"] = mode
                CHAOS_STATE["delay_seconds"] = delay
            self._send_json(200, {"updated": True, **CHAOS_STATE})
            return

        if not self._apply_chaos():
            return
        self._send_json(200, {"login": "simulated_ok"})


if __name__ == "__main__":
    port = int(os.getenv("PORT", "8080"))
    server = ThreadingHTTPServer(("0.0.0.0", port), MoodleMockHandler)
    print(f"demo-moodle listening on :{port}", flush=True)
    server.serve_forever()
