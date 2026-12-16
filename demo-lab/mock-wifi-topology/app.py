"""Simulador de topologia Wi-Fi universitaria por pisos y aulas (Pisos 1 y 2).

Expone un puerto independiente por dispositivo para que Zabbix valide TCP/HTTP,
latencia del enlace ISP y supresion de alertas por dependencias padre-hijo.
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

STATE_LOCK = threading.Lock()
TOPOLOGY_STATE: dict[str, object] = {
    "fw-borde": "up",
    "isp_latency_ms": 14,
    "sw-piso1": "up",
    "ap-p1-101": "up",
    "ap-p1-102": "up",
    "ap-p1-103": "up",
    "sw-piso2": "up",
    "ap-p2-201": "up",
    "ap-p2-202": "up",
    "ap-p2-203": "up",
}

DEVICE_PORTS = {
    8100: ("fw-borde", []),
    8101: ("sw-piso1", ["fw-borde"]),
    8111: ("ap-p1-101", ["fw-borde", "sw-piso1"]),
    8112: ("ap-p1-102", ["fw-borde", "sw-piso1"]),
    8113: ("ap-p1-103", ["fw-borde", "sw-piso1"]),
    8102: ("sw-piso2", ["fw-borde"]),
    8121: ("ap-p2-201", ["fw-borde", "sw-piso2"]),
    8122: ("ap-p2-202", ["fw-borde", "sw-piso2"]),
    8123: ("ap-p2-203", ["fw-borde", "sw-piso2"]),
}


def is_device_effective_up(device_name: str, parents: list[str]) -> bool:
    with STATE_LOCK:
        if TOPOLOGY_STATE.get(device_name) != "up":
            return False
        for parent in parents:
            if TOPOLOGY_STATE.get(parent) != "up":
                return False
    return True


def make_handler(port: int):
    device_name, parents = DEVICE_PORTS[port]

    class DeviceHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            return

        def _send(self, status: int, content_type: str, body: str) -> None:
            raw = body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            if port == 8100 and parsed.path == "/status":
                with STATE_LOCK:
                    self._send(200, "application/json", json.dumps(TOPOLOGY_STATE))
                return

            if port == 8100 and parsed.path == "/latency":
                if not is_device_effective_up(device_name, parents):
                    self._send(503, "text/plain", "0")
                    return
                with STATE_LOCK:
                    lat = int(TOPOLOGY_STATE["isp_latency_ms"])
                self._send(200, "text/plain", str(lat))
                return

            if is_device_effective_up(device_name, parents):
                self._send(200, "text/plain", "1")
            else:
                self._send(503, "text/plain", "0")

        def do_POST(self) -> None:
            if port != 8100:
                self._send(404, "application/json", '{"error":"only on control port 8100"}')
                return
            parsed = urlparse(self.path)
            if parsed.path != "/chaos":
                self._send(404, "application/json", '{"error":"not_found"}')
                return

            params = parse_qs(parsed.query)
            target = params.get("target", [""])[0]
            state = params.get("state", ["up"])[0]

            with STATE_LOCK:
                if target == "recover":
                    for k in list(TOPOLOGY_STATE.keys()):
                        TOPOLOGY_STATE[k] = 14 if k == "isp_latency_ms" else "up"
                elif target == "isp":
                    TOPOLOGY_STATE["isp_latency_ms"] = 280 if state == "slow" else 14
                elif target in TOPOLOGY_STATE and state in ("up", "down"):
                    TOPOLOGY_STATE[target] = state
                else:
                    self._send(400, "application/json", '{"error":"invalid target or state"}')
                    return
                snapshot = dict(TOPOLOGY_STATE)

            self._send(200, "application/json", json.dumps({"updated": True, "state": snapshot}))

    return DeviceHandler


def serve_port(port: int) -> None:
    server = ThreadingHTTPServer(("0.0.0.0", port), make_handler(port))
    server.serve_forever()


if __name__ == "__main__":
    threads = []
    for p in DEVICE_PORTS:
        t = threading.Thread(target=serve_port, args=(p,), daemon=True)
        t.start()
        threads.append(t)
    print(f"demo-wifi-topology listening on ports {sorted(DEVICE_PORTS.keys())}", flush=True)
    for t in threads:
        t.join()
