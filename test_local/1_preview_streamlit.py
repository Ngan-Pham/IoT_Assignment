"""
SCRIPT 1: Xem giao dien Web Dashboard cua Duyen (Streamlit + Gemini LLM) chay local
khong can cam ESP32 hay Relay.

Cach chay:
    python .\test_local\1_preview_streamlit.py
Sau do mo trinh duyet tai: http://localhost:8501
"""

import json
import os
import subprocess
import sys
import time

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
GW_DIR = os.path.join(ROOT_DIR, "Gateway_Cloud_AI")
STATE_FILE = os.path.join(GW_DIR, "latest_state.json")


def seed_sample_state():
    """Ghi 1 mau trang thai day du cac truong AI moi nhat de Streamlit hien thi ngay."""
    sample = {
        "temperature": 31.8,
        "humidity": 52.0,
        "vpd": 2.256,
        "signal_status": "Rapid_Heat_Surge",
        "light_state": "Intense_Sun",
        "light_conf": 0.89,
        "temp_predicted": 34.4,
        "hum_predicted": 47.5,
        "vpd_predicted": 2.861,
        "light_predicted": "Intense_Sun",
        "crop_risk": "Severe_Heat_Stress",
        "fan_status": 1,
        "vent_status": 0,
        "shade_status": 1,
        "mist_status": 1,
        "relays": {"fan": True, "vent": False, "shade": True, "mist": True},
        "timestamp": time.strftime("%H:%M:%S"),
        "status": {"coreiot": True, "input": "local_preview"},
    }
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(sample, f, ensure_ascii=False, indent=2)
    print(f"[Preview 1] Da ghi du lieu mau vao {STATE_FILE}")


def main():
    seed_sample_state()
    print("[Preview 1] Dang khoi dong Streamlit Dashboard tai http://localhost:8501 ...")
    print("[Preview 1] Nhan Ctrl+C de dung.")
    subprocess.run(
        [sys.executable, "-m", "streamlit", "run", "app_streamlit.py"],
        cwd=GW_DIR,
    )


if __name__ == "__main__":
    main()
