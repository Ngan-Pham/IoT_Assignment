"""
SCRIPT 2: Xem giao dien Web Offline cuu ho (On-device Web Server cua Yolo:UNO)
chay ngay tren may tinh, khong can nap code len ESP32.

Script tu dong trich xuat chinh xac 100% HTML/CSS/JS tu src/web_server_task.cpp
va gia lap cac endpoint /data, /relay giong het ESP32.

Cach chay:
    python .\test_local\2_preview_offline_web.py
Sau do mo trinh duyet tai: http://localhost:8080
"""

import json
import math
import os
import re
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
WEB_CPP = os.path.join(ROOT_DIR, "src", "web_server_task.cpp")
PORT = 8080

STATE = {
    "temp": 30.4,
    "hum": 58.5,
    "tinyml": "Moderate_Sun",
    "ble": True,
    "relays": [True, False, False, False],
}


def extract_index_html() -> str:
    with open(WEB_CPP, "r", encoding="utf-8") as f:
        src = f.read()
    m = re.search(r'R"rawliteral\((.*?)\)rawliteral"', src, re.DOTALL)
    if not m:
        raise RuntimeError("Khong tim thay INDEX_HTML trong src/web_server_task.cpp")
    return m.group(1)


HTML_PAGE = extract_index_html()


def build_data_json() -> bytes:
    t = STATE["temp"]
    h = STATE["hum"]
    svp = 0.61078 * math.exp((17.27 * t) / (t + 237.3))
    vpd = round(svp * (1.0 - h / 100.0), 3)
    payload = {
        "temp": round(t, 1),
        "hum": round(h, 1),
        "vpd": vpd,
        "tinyml": STATE["tinyml"],
        "ble": STATE["ble"],
        "relay": STATE["relays"][0],
        "relays": STATE["relays"],
    }
    return json.dumps(payload).encode("utf-8")


class OfflineRescueHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        print(f"[OfflineWeb] {self.address_string()} - {format % args}")

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/":
            body = HTML_PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if parsed.path == "/data":
            body = build_data_json()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if parsed.path == "/relay":
            qs = parse_qs(parsed.query)
            turn_on = qs.get("state", [""])[0] == "on"
            ch = qs.get("ch", [""])[0]
            if ch == "all":
                STATE["relays"] = [turn_on] * 4
            elif ch.isdigit():
                idx = int(ch) - 1
                if 0 <= idx < 4:
                    STATE["relays"][idx] = turn_on
            elif "state" in qs:
                STATE["relays"][0] = turn_on

            body = build_data_json()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        self.send_error(404, "Not Found")


def main():
    print("=" * 64)
    print(f"[Preview 2] Web Offline cuu ho (trich xuat tu src/web_server_task.cpp)")
    print(f"            Mo trinh duyet tai: http://localhost:{PORT}")
    print("            Nhan Ctrl+C de dung.")
    print("=" * 64)
    HTTPServer(("127.0.0.1", PORT), OfflineRescueHandler).serve_forever()


if __name__ == "__main__":
    main()
