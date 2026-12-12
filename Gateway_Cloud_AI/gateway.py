import csv
import json
import os
import time
import random
import serial
import paho.mqtt.client as mqtt
from ai_forecast import MicroclimateForecaster

# ================= CẤU HÌNH HỆ THỐNG =================
COREIOT_HOST = "app.coreiot.io"
COREIOT_PORT = 1883
ACCESS_TOKEN = "32LLgKexAi6hzZ8wm1ON"

MOCK_SERIAL = False       # Đổi thành False khi cắm cáp USB thật với YoloUNO #1
SERIAL_PORT = "COM13"     # Kiểm tra cổng COM trong Device Manager của Windows
BAUD_RATE = 115200

STATE_FILE = "latest_state.json"   # trạng thái mới nhất cho Streamlit
HISTORY_FILE = "history.csv"       # lịch sử số liệu để vẽ biểu đồ xu hướng
EVENTS_FILE = "events.jsonl"       # nhật ký sự kiện (relay đổi trạng thái, VPD, dự báo)
COMMAND_DIR = "commands"           # Streamlit thả lệnh điều khiển thủ công vào đây
# ====================================================

forecaster = MicroclimateForecaster(window_size=15)
ser = None
relay_states = {"fan": False, "vent": False, "shade": False, "mist": False}
RELAY_LABELS = {
    "fan": "Circulation fan",
    "vent": "Exhaust / Vent fan",
    "shade": "Sun shade screen",
    "mist": "Misting pump",
    "all": "All relays",
}

coreiot_connected = False

# Theo dõi sự kiện VPD, tín hiệu cảm biến & ánh sáng ảo TinyML
VPD_ZONES = [(0.4, "too low"), (0.8, "low"), (1.2, "optimal"), (1.5, "high"), (99, "stress")]
ZONE_STABLE_READINGS = 3
current_zone = None
zone_candidate = None
zone_candidate_count = 0
forecast_alert_active = False
last_signal_status = "Stable"
last_light_state = None

HISTORY_FIELDS = ["time", "temperature", "humidity", "temp_predicted",
                  "hum_predicted", "vpd", "vpd_predicted", "fan", "mist"]


# ================= GHI FILE CHO STREAMLIT =================
def save_local_state(payload: dict):
    """Lưu dữ liệu mới nhất ra file JSON cho Streamlit UI đọc"""
    data = {
        **payload,
        "relays": relay_states,
        "timestamp": time.strftime("%H:%M:%S"),
        "status": {"coreiot": coreiot_connected, "input": "mock" if MOCK_SERIAL else "serial"},
    }
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def refresh_state_relays():
    """Cập nhật nhanh trạng thái relay trong file để UI thấy ngay, không chờ vòng lặp sau"""
    if not os.path.exists(STATE_FILE):
        return
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        data["relays"] = dict(relay_states)
        data["fan_status"] = int(relay_states["fan"])
        data["vent_status"] = int(relay_states["vent"])
        data["shade_status"] = int(relay_states["shade"])
        data["mist_status"] = int(relay_states["mist"])
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"[State] Could not refresh relays: {e}")

def append_history(t: dict):
    """Thêm một dòng vào history.csv (tự tạo header ở lần đầu)"""
    is_new = not os.path.exists(HISTORY_FILE)
    with open(HISTORY_FILE, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if is_new:
            w.writerow(HISTORY_FIELDS)
        w.writerow([
            time.strftime("%Y-%m-%d %H:%M:%S"),
            t["temperature"], t["humidity"], t["temp_predicted"],
            t["hum_predicted"], t["vpd"], t["vpd_predicted"], t["fan_status"], t["mist_status"],
        ])

def log_event(kind: str, message: str):
    """Ghi một sự kiện vào events.jsonl. kind: actuator | vpd | forecast | system"""
    entry = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "type": kind, "message": message}
    with open(EVENTS_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    print(f"[Event] {message}")


# ================= ĐIỀU KHIỂN RELAY =================
def send_command_to_esp32(device: str, state: bool, source: str = "CoreIOT"):
    """Gửi lệnh điều khiển Relay xuống YoloUNO #1 qua cổng Serial (hỗ trợ 4 relay + 'all')"""
    if device == "all":
        changed = any(v != state for v in relay_states.values())
        for k in relay_states:
            relay_states[k] = state
    elif device in relay_states:
        changed = relay_states[device] != state
        relay_states[device] = state
    else:
        print(f"[RPC] Unknown device '{device}', ignored")
        return

    cmd = json.dumps({"cmd": "setRelay", "device": device, "state": int(state)}) + "\n"
    print(f"[RPC -> ESP32] Sending command: {cmd.strip()}")
    if ser and ser.is_open:
        ser.write(cmd.encode("utf-8"))
    if changed:
        log_event("actuator", f"{RELAY_LABELS[device]} turned {'on' if state else 'off'} from {source}")

def process_ui_commands():
    """Đọc các lệnh bật/tắt thủ công mà Streamlit thả vào thư mục commands/"""
    if not os.path.isdir(COMMAND_DIR):
        return
    handled = False
    for name in sorted(os.listdir(COMMAND_DIR)):
        if not name.endswith(".json"):   # bỏ qua file .tmp đang ghi dở
            continue
        path = os.path.join(COMMAND_DIR, name)
        try:
            with open(path, "r", encoding="utf-8") as f:
                cmd = json.load(f)
            send_command_to_esp32(cmd["device"], bool(cmd["state"]), source="dashboard")
            handled = True
        except Exception as e:
            print(f"[UI command error] {name}: {e}")
        finally:
            try:
                os.remove(path)
            except OSError:
                pass
    if handled:
        refresh_state_relays()


# ================= SỰ KIỆN VPD / DỰ BÁO =================
def vpd_zone(v: float) -> str:
    for upper, name in VPD_ZONES:
        if v < upper:
            return name
    return "stress"

def fallback_virtual_light(temp: float, hum: float) -> tuple[str, float]:
    """Dùng khi chạy chế độ MOCK_SERIAL (không cắm Yolo:UNO thật)"""
    if temp < 17.0:
        return "Night_Dark", 0.78
    if temp < 23.0 or hum > 78.0:
        return "Cloudy_LowLight", 0.65
    if temp < 31.0:
        return "Moderate_Sun", 0.72
    return "Intense_Sun", 0.86

def track_vpd_events(vpd: float, vpd_pred: float, signal_status: str, light_state: str, light_pred: str):
    global current_zone, zone_candidate, zone_candidate_count, forecast_alert_active
    global last_signal_status, last_light_state

    zone = vpd_zone(vpd)
    if current_zone is None:
        current_zone = zone
    elif zone != current_zone:
        if zone == zone_candidate:
            zone_candidate_count += 1
        else:
            zone_candidate, zone_candidate_count = zone, 1
        if zone_candidate_count >= ZONE_STABLE_READINGS:
            log_event("vpd", f"VPD moved from the {current_zone} zone to the {zone} zone ({vpd} kPa)")
            current_zone = zone
            zone_candidate, zone_candidate_count = None, 0
    else:
        zone_candidate, zone_candidate_count = None, 0

    if vpd_pred > 1.5 and not forecast_alert_active:
        forecast_alert_active = True
        log_event("forecast", f"Forecast VPD {vpd_pred} kPa (+1h, {light_pred}) is above 1.5 kPa; pre-cooling may start")
    elif vpd_pred <= 1.5 and forecast_alert_active:
        forecast_alert_active = False
        log_event("forecast", f"Forecast VPD back to {vpd_pred} kPa, below the 1.5 kPa limit")

    if signal_status != last_signal_status:
        if signal_status != "Stable":
            log_event("signal", f"TinyML signal gatekeeper detected: {signal_status}")
        last_signal_status = signal_status

    if light_state and light_state != last_light_state:
        if last_light_state is not None:
            log_event("light", f"Virtual light sensor changed from {last_light_state} to {light_state} (+1h forecast: {light_pred})")
        last_light_state = light_state


# --- Xử lý kết nối & Nhận lệnh RPC từ CoreIOT ---
def on_connect(client, userdata, flags, rc):
    global coreiot_connected
    if rc == 0:
        coreiot_connected = True
        print("[CoreIOT] Connected to MQTT Broker successfully!")
        client.subscribe("v1/devices/me/rpc/request/+")
        log_event("system", "Connected to CoreIOT")
    else:
        coreiot_connected = False
        print(f"[CoreIOT] Connection failed, return code: {rc}")

def on_disconnect(client, userdata, rc):
    global coreiot_connected
    coreiot_connected = False
    log_event("system", "Disconnected from CoreIOT")

def on_message(client, userdata, msg):
    """Nhận lệnh RPC từ nút gạt Dashboard hoặc từ RuleChain tự động"""
    topic = msg.topic
    request_id = topic.split("/")[-1]
    try:
        data = json.loads(msg.payload.decode("utf-8"))
        print(f"[CoreIOT RPC] Received request: {data}")
        method = data.get("method")
        params = data.get("params", {})

        if method == "setRelay":
            # Hỗ trợ cả dạng params là dict {"device": "fan", "state": true} hoặc boolean
            if isinstance(params, dict):
                dev = params.get("device", "fan")
                st = bool(params.get("state", False))
                send_command_to_esp32(dev, st, source="CoreIOT")
            elif isinstance(params, bool):
                send_command_to_esp32("fan", params, source="CoreIOT")
            refresh_state_relays()

        # Phản hồi lại CoreIOT để nút gạt trên Dashboard cập nhật trạng thái
        client.publish(f"v1/devices/me/rpc/response/{request_id}", json.dumps(relay_states))
    except Exception as e:
        print(f"[RPC Error] {e}")

def read_sensor_data() -> dict:
    """Đọc dữ liệu từ Serial thật hoặc giả lập khi chưa cắm mạch"""
    if not MOCK_SERIAL and ser and ser.is_open:
        latest_json = None
        while ser.in_waiting > 0:
            line = ser.readline().decode("utf-8", errors="ignore").strip()
            if line.startswith("{") and line.endswith("}"):
                try:
                    latest_json = json.loads(line)
                except json.JSONDecodeError:
                    pass
        return latest_json
    elif MOCK_SERIAL:
        # Giả lập dữ liệu dao động tự nhiên
        temp = round(random.uniform(27.5, 34.5), 1)
        hum = round(random.uniform(55.0, 82.0), 1)
        return {"temperature": temp, "humidity": hum, "soil_moisture": 64, "source": "mock_gateway"}
    return None

def main():
    global ser
    if not MOCK_SERIAL:
        ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=1)
        time.sleep(2)
        print(f"[Serial] Opened port {SERIAL_PORT}")

    client = mqtt.Client()
    client.username_pw_set(ACCESS_TOKEN)
    client.on_connect = on_connect
    client.on_disconnect = on_disconnect
    client.on_message = on_message
    client.connect(COREIOT_HOST, COREIOT_PORT, 60)
    client.loop_start()

    log_event("system", "Gateway started")
    print("[Gateway] Starting telemetry acquisition & AI forecasting stream...")
    try:
        while True:
            raw = read_sensor_data()
            if raw:
                temp = float(raw.get("temperature", raw.get("temp", 28.0)))
                hum = float(raw.get("humidity", raw.get("hum", 65.0)))

                # Bước 1: Đọc kết quả Signal Gatekeeper & Virtual Light Sensor từ TinyML trên Yolo:UNO
                signal_status = str(raw.get("signal_status", "Stable"))
                if signal_status == "Sensor_Fault_Noise":
                    log_event("signal", f"Dropped corrupted reading (T={temp}°C, H={hum}%) flagged by Edge TinyML")
                    print(f"[Gatekeeper] Dropped Sensor_Fault_Noise sample: T={temp}°C, H={hum}%")
                    continue

                if "light_state" in raw:
                    light_state = str(raw.get("light_state", "Moderate_Sun"))
                    light_conf = round(float(raw.get("light_conf", 0.0)), 3)
                else:
                    light_state, light_conf = fallback_virtual_light(temp, hum)

                # Bước 2: Chạy Gateway AI dự báo 1 giờ tới (Nhiệt độ, Độ ẩm, VPD, Trạng thái ánh sáng)
                temp_pred = forecaster.predict_next_hour(temp)
                hum_pred = forecaster.predict_next_hour_humidity(hum)
                vpd = forecaster.calculate_vpd(temp, hum)
                vpd_pred = forecaster.calculate_vpd(temp_pred, hum_pred)
                light_pred = forecaster.predict_next_hour_light(light_state)
                crop_risk = forecaster.classify_crop_risk(temp_pred, hum_pred, vpd_pred, light_pred)

                telemetry = {
                    "temperature": temp,
                    "humidity": hum,
                    "vpd": vpd,
                    "signal_status": signal_status,
                    "light_state": light_state,
                    "light_conf": light_conf,
                    "temp_predicted": temp_pred,
                    "hum_predicted": hum_pred,
                    "vpd_predicted": vpd_pred,
                    "light_predicted": light_pred,
                    "crop_risk": crop_risk,
                    "fan_status": int(relay_states["fan"]),
                    "vent_status": int(relay_states["vent"]),
                    "shade_status": int(relay_states["shade"]),
                    "mist_status": int(relay_states["mist"]),
                    "all_relays_status": int(all(relay_states.values())),
                }

                # Bước 3: Gửi lên CoreIOT Cloud (RuleChain phân loại nguy cơ cây trồng & điều khiển Relay)
                client.publish("v1/devices/me/telemetry", json.dumps(telemetry))
                save_local_state(telemetry)
                append_history(telemetry)
                track_vpd_events(vpd, vpd_pred, signal_status, light_state, light_pred)
                print(
                    f"[Telemetry] Sig={signal_status} | T={temp}->{temp_pred}°C | H={hum}->{hum_pred}% | "
                    f"VPD={vpd}->{vpd_pred} kPa | Light={light_state}({light_conf:.2f})->{light_pred} | Risk={crop_risk}"
                )

            # Chờ ~3 giây, nhưng kiểm tra lệnh từ giao diện mỗi 0.5 giây cho kịp phản hồi
            for _ in range(6):
                process_ui_commands()
                time.sleep(0.5)
    except KeyboardInterrupt:
        print("\n[Gateway] Program stopped by user.")
    finally:
        client.loop_stop()
        if ser and ser.is_open:
            ser.close()

if __name__ == "__main__":
    main()