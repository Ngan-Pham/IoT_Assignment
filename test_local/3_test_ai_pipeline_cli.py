"""
SCRIPT 3: Test tuong tac toan bo 4 tang AI ngay tren terminal (khong can ESP32).
Ban nhap: <nhiet_do> <do_am>  (vd: 28.5 65)
Hoac go:  ask <cau_hoi>       (vd: ask Tai sao quat lai bat?) de hoi thu Gemini LLM!
Hoac go:  q                   de thoat.

Script su dung CHINH XAC:
- Trong so MLP that doc tu include/tinyml_model.h (giong 100% ESP32-S3)
- Logic kiem dinh 5 mau & chon gia tri sach giong 100% src/tinyml_task.cpp
- MicroclimateForecaster that tu Gateway_Cloud_AI/ai_forecast.py
- Logic CoreIOT RuleChain tu Gateway_Cloud_AI/root_rule_chain.json
- Prompt ngu canh giong 100% Gateway_Cloud_AI/app_streamlit.py (build_context)
"""

import math
import os
import re
import statistics
import sys
import numpy as np

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
GW_DIR = os.path.join(ROOT_DIR, "Gateway_Cloud_AI")
HEADER_PATH = os.path.join(ROOT_DIR, "include", "tinyml_model.h")

sys.path.insert(0, GW_DIR)
from ai_forecast import MicroclimateForecaster

LIGHT_LABELS = ["Night_Dark", "Cloudy_LowLight", "Moderate_Sun", "Intense_Sun"]


def load_cpp_mlp_weights():
    """Doc dung trong so da train tu include/tinyml_model.h de suy luan y het ESP32."""
    with open(HEADER_PATH, "r", encoding="utf-8") as f:
        text = f.read()

    def parse_array(name, shape):
        m = re.search(rf"{name}\[.*?=\s*\{{(.*?)\}};", text, re.DOTALL)
        if not m:
            raise RuntimeError(f"Khong tim thay mang {name} trong {HEADER_PATH}")
        nums = [float(x) for x in re.findall(r"[-+]?\d+\.\d+", m.group(1))]
        return np.array(nums, dtype=np.float32).reshape(shape)

    return {
        "mean": parse_array("TINYML_MEAN", (5,)),
        "scale": parse_array("TINYML_SCALE", (5,)),
        "w0": parse_array("TINYML_W0", (5, 32)),
        "b0": parse_array("TINYML_B0", (32,)),
        "w1": parse_array("TINYML_W1", (32, 16)),
        "b1": parse_array("TINYML_B1", (16,)),
        "w2": parse_array("TINYML_W2", (16, 4)),
        "b2": parse_array("TINYML_B2", (4,)),
    }


def run_cpp_virtual_light_mlp(weights, temp_c, hum_pct, dt, dh):
    svp = 0.61078 * math.exp((17.27 * temp_c) / (temp_c + 237.3))
    vpd = svp * (1.0 - hum_pct / 100.0)
    x = (np.array([temp_c, hum_pct, vpd, dt, dh], dtype=np.float32) - weights["mean"]) / weights["scale"]
    h1 = np.maximum(0.0, x @ weights["w0"] + weights["b0"])
    h2 = np.maximum(0.0, h1 @ weights["w1"] + weights["b1"])
    logits = h2 @ weights["w2"] + weights["b2"]
    logits = logits - np.max(logits)
    probs = np.exp(logits) / np.sum(np.exp(logits))
    best_idx = int(np.argmax(probs))
    return LIGHT_LABELS[best_idx], float(probs[best_idx]), {LIGHT_LABELS[i]: float(probs[i]) for i in range(4)}


def build_llm_context(state: dict) -> str:
    fan = "ON" if state["fan"] else "OFF"
    mist = "ON" if state["mist"] else "OFF"
    return "\n".join([
        "You are an agronomist for a smart greenhouse microclimate station.",
        "Current telemetry, Edge TinyML inference, 1-hour Gateway forecast & RuleChain crop risk:",
        f"- Temperature: {state['temperature']} °C (1-hour Gateway forecast: {state['temp_predicted']} °C)",
        f"- Relative humidity: {state['humidity']} % (1-hour Gateway forecast: {state['hum_predicted']} %)",
        f"- VPD: {state['vpd']} kPa (1-hour Gateway forecast: {state['vpd_predicted']} kPa)",
        f"- Edge TinyML Signal Status: {state['signal_status']}",
        f"- Edge TinyML Virtual Light / Solar Radiation: {state['light_state']} ({state['light_conf']*100:.0f}% conf) -> 1-hour forecast: {state['light_predicted']}",
        f"- RuleChain Crop Risk Classification: {state['crop_risk']}",
        f"- Circulation fan: {fan}; misting pump: {mist}",
    ])


def ask_gemini(question: str, context: str):
    try:
        from dotenv import load_dotenv
        from google import genai
        from google.genai import types
    except ImportError:
        print("  [LLM] Chua cai thu vien google-genai / python-dotenv.")
        return

    load_dotenv(os.path.join(GW_DIR, ".env"))
    api_key = os.getenv("GEMINI_API_KEY")
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    if not api_key:
        print("  [LLM] Chua co GEMINI_API_KEY trong Gateway_Cloud_AI/.env")
        return

    print(f"  [LLM] Dang goi Gemini ({model})...")
    client = genai.Client(api_key=api_key)
    resp = client.models.generate_content(
        model=model,
        contents=question,
        config=types.GenerateContentConfig(system_instruction=context),
    )
    print("\n--- TRA LOI TU AI NONG NGHIEP (GEMINI) ---")
    print(resp.text)
    print("------------------------------------------\n")


def main():
    weights = load_cpp_mlp_weights()
    forecaster = MicroclimateForecaster(window_size=15)
    win_t, win_h = [], []
    last_state = None
    last_light = ("Moderate_Sun", 0.70, {})

    print("=" * 72)
    print("  TEST LOCAL 4 TANG AI: TinyML -> Gateway AI -> RuleChain -> Gemini LLM")
    print("=" * 72)
    print("Huong dan:")
    print("  - Nhap: <nhiet_do> <do_am>   (vd: 28.5 65  hoac  34.0 45  hoac  95 10 de test nhieu)")
    print("  - Goi LLM: ask <cau hoi>     (vd: ask Tinh trang cay hien tai the nao?)")
    print("  - Thoat: q")
    print("-" * 72)

    while True:
        try:
            raw = input("\nNhap (T H) hoac 'ask ...' > ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not raw or raw.lower() in ("q", "quit", "exit"):
            break

        if raw.lower().startswith("ask "):
            if not last_state:
                print("  Hay nhap it nhat 1 cap (T H) truoc khi hoi AI nong nghiep!")
                continue
            ask_gemini(raw[4:].strip(), build_llm_context(last_state))
            continue

        parts = raw.replace(",", " ").split()
        if len(parts) != 2:
            print("  Sai dinh dang! Vui long nhap 2 so, vd: 30.5 55")
            continue
        try:
            raw_t, raw_h = float(parts[0]), float(parts[1])
        except ValueError:
            print("  Gia tri khong hop le! Vui long nhap so.")
            continue

        # ==================== TANG 1: TINYML TREN ESP32-S3 ====================
        med_t = statistics.median(win_t) if win_t else raw_t
        med_h = statistics.median(win_h) if win_h else raw_h
        out_of_range = (raw_t < 0 or raw_t > 60 or raw_h < 5 or raw_h > 100)
        is_spike = (len(win_t) >= 3) and (abs(raw_t - med_t) > 4.0 or abs(raw_h - med_h) > 15.0)

        dt, dh = 0.0, 0.0
        if out_of_range or is_spike:
            sig_status = "Sensor_Fault_Noise"
            sel_t, sel_h = med_t, med_h
        else:
            win_t.append(raw_t)
            win_h.append(raw_h)
            if len(win_t) > 5:
                win_t.pop(0)
                win_h.pop(0)
            dt = raw_t - win_t[0]
            dh = raw_h - win_h[0]
            range_t = max(win_t) - min(win_t)
            range_h = max(win_h) - min(win_h)

            if dt >= 0.8:
                sig_status = "Rapid_Heat_Surge"
                sel_t, sel_h = raw_t, raw_h
            elif dh >= 4.0:
                sig_status = "Rapid_Humid_Spike"
                sel_t, sel_h = raw_t, raw_h
            elif range_t < 0.8 and range_h < 4.0:
                sig_status = "Stable"
                sel_t, sel_h = sum(win_t) / len(win_t), sum(win_h) / len(win_h)
            else:
                sig_status = "Fluctuating"
                sel_t, sel_h = statistics.median(win_t), statistics.median(win_h)

        if sig_status != "Sensor_Fault_Noise":
            last_light = run_cpp_virtual_light_mlp(weights, sel_t, sel_h, dt, dh)
        light_state, light_conf, light_probs = last_light

        print("\n[TANG 1 - TINYML TREN ESP32-S3]")
        print(f"  - Cua so 5 mau hien tai : T={ [round(x,1) for x in win_t] }, H={ [round(x,1) for x in win_h] }")
        print(f"  - Signal Gatekeeper     : {sig_status}")
        print(f"  - Gia tri sach duoc chon: T={sel_t:.2f}°C, H={sel_h:.2f}% (dT={dt:+.2f}, dH={dh:+.2f})")
        print(f"  - Virtual Light (MLP)   : {light_state} (conf={light_conf*100:.1f}%)")
        if light_probs:
            prob_str = ", ".join(f"{k}: {v*100:.1f}%" for k, v in light_probs.items())
            print(f"    (Phan bo 4 lop anh sang: {prob_str})")

        # ==================== TANG 2: GATEWAY AI TREN PC ====================
        print("\n[TANG 2 - GATEWAY AI TREN PC (ai_forecast.py)]")
        if sig_status == "Sensor_Fault_Noise":
            print("  -> DA CHAN MAU NHIEU! Khong dua vao mo hinh du bao 1h de tranh sai lech.")
            continue

        temp_pred = forecaster.predict_next_hour(sel_t)
        hum_pred = forecaster.predict_next_hour_humidity(sel_h)
        vpd_now = forecaster.calculate_vpd(sel_t, sel_h)
        vpd_pred = forecaster.calculate_vpd(temp_pred, hum_pred)
        light_pred = forecaster.predict_next_hour_light(light_state)

        print(f"  - Nhiet do (+1h)  : {sel_t:.1f}°C  --> {temp_pred:.2f}°C")
        print(f"  - Do am (+1h)     : {sel_h:.1f}%   --> {hum_pred:.2f}%")
        print(f"  - VPD (+1h)       : {vpd_now:.3f} kPa --> {vpd_pred:.3f} kPa")
        print(f"  - Anh sang (+1h)  : {light_state} --> {light_pred}")

        # ==================== TANG 3: COREIOT RULECHAIN ====================
        crop_risk = forecaster.classify_crop_risk(temp_pred, hum_pred, vpd_pred, light_pred)
        rc_trigger = (temp_pred > 33.0) or (vpd_pred > 1.5)
        fan_on = rc_trigger or (crop_risk in ("Severe_Heat_Stress", "High_VPD_Stress", "High_Humidity_Fungus"))
        mist_on = crop_risk in ("Severe_Heat_Stress", "High_VPD_Stress")

        print("\n[TANG 3 - COREIOT RULECHAIN (root_rule_chain.json + Crop Risk)]")
        print(f"  - Phan loai nguy co cay trong : {crop_risk}")
        print(f"  - Dieu kien root_rule_chain   : (temp_predicted > 33.0 || vpd_predicted > 1.5) => {rc_trigger}")
        print(f"  - Hanh dong Relay & Telegram  : Fan={'ON' if fan_on else 'OFF'} | Mist={'ON' if mist_on else 'OFF'} | Telegram={'GUI CANH BAO' if rc_trigger else 'Khong'}")

        # ==================== TANG 4: AI NONG NGHIEP (GEMINI LLM) ====================
        last_state = {
            "temperature": round(sel_t, 2),
            "humidity": round(sel_h, 2),
            "vpd": vpd_now,
            "signal_status": sig_status,
            "light_state": light_state,
            "light_conf": light_conf,
            "temp_predicted": temp_pred,
            "hum_predicted": hum_pred,
            "vpd_predicted": vpd_pred,
            "light_predicted": light_pred,
            "crop_risk": crop_risk,
            "fan": fan_on,
            "mist": mist_on,
        }
        print("\n[TANG 4 - NGU CANH DUA VAO AI NONG NGHIEP (GEMINI LLM)]")
        for line in build_llm_context(last_state).splitlines()[2:]:
            print("  " + line)
        print("  (Go 'ask <cau hoi>' de hoi thu Gemini voi ngu canh tren!)")


if __name__ == "__main__":
    main()
