import json
import time
import random
import threading
import serial
import paho.mqtt.client as mqtt
from ai_forecast import MicroclimateForecaster

# ================= CẤU HÌNH HỆ THỐNG =================
COREIOT_HOST = "app.coreiot.io"
COREIOT_PORT = 1883
ACCESS_TOKEN = "32LLgKexAi6hzZ8wm1ON"

MOCK_SERIAL = True       # Đổi thành False khi cắm cáp USB thật với YoloUNO #1
SERIAL_PORT = "COM3"     # Kiểm tra cổng COM trong Device Manager của Windows
BAUD_RATE = 115200

STATE_FILE = "latest_state.json"
# ====================================================

forecaster = MicroclimateForecaster(window_size=15)
ser = None
relay_states = {"fan": False, "mist": False}

def save_local_state(payload: dict):
    """Lưu dữ liệu mới nhất ra file JSON cho Streamlit UI đọc"""
    data = {**payload, "relays": relay_states, "timestamp": time.strftime("%H:%M:%S")}
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def send_command_to_esp32(device: str, state: bool):
    """Gửi lệnh điều khiển Relay xuống YoloUNO #1 qua cổng Serial"""
    relay_states[device] = state
    cmd = json.dumps({"cmd": "setRelay", "device": device, "state": int(state)}) + "\n"
    print(f"[RPC -> ESP32] Sending command: {cmd.strip()}")
    if ser and ser.is_open:
        ser.write(cmd.encode("utf-8"))

# --- Xử lý kết nối & Nhận lệnh RPC từ CoreIOT ---
def on_connect(client, userdata, flags, rc):
    if rc == 0:
        print("[CoreIOT] Connected to MQTT Broker successfully!")
        client.subscribe("v1/devices/me/rpc/request/+")
    else:
        print(f"[CoreIOT] Connection failed, return code: {rc}")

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
                send_command_to_esp32(dev, st)
            elif isinstance(params, bool):
                send_command_to_esp32("fan", params)

        # Phản hồi lại CoreIOT để nút gạt trên Dashboard cập nhật trạng thái
        client.publish(f"v1/devices/me/rpc/response/{request_id}", json.dumps(relay_states))
    except Exception as e:
        print(f"[RPC Error] {e}")

def read_sensor_data() -> dict:
    """Đọc dữ liệu từ Serial thật hoặc giả lập khi chưa cắm mạch"""
    if not MOCK_SERIAL and ser and ser.in_waiting > 0:
        line = ser.readline().decode("utf-8", errors="ignore").strip()
        if line.startswith("{") and line.endswith("}"):
            return json.loads(line)
        return None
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
    client.on_message = on_message
    client.connect(COREIOT_HOST, COREIOT_PORT, 60)
    client.loop_start()

    print("[Gateway] Starting telemetry acquisition & AI forecasting stream...")
    try:
        while True:
            raw = read_sensor_data()
            if raw:
                temp = float(raw.get("temperature", raw.get("temp", 28.0)))
                hum = float(raw.get("humidity", raw.get("hum", 65.0)))

                # Chạy AI dự báo & tính VPD
                temp_pred = forecaster.predict_next_hour(temp)
                vpd = forecaster.calculate_vpd(temp, hum)
                vpd_pred = forecaster.calculate_vpd(temp_pred, hum)

                telemetry = {
                    "temperature": temp,
                    "humidity": hum,
                    "temp_predicted": temp_pred,
                    "vpd": vpd,
                    "vpd_predicted": vpd_pred,
                    "fan_status": int(relay_states["fan"]),
                    "mist_status": int(relay_states["mist"])
                }

                client.publish("v1/devices/me/telemetry", json.dumps(telemetry))
                save_local_state(telemetry)
                print(f"[Telemetry] T={temp}°C -> T_1h={temp_pred}°C | H={hum}% | VPD={vpd} kPa")

            time.sleep(3)
    except KeyboardInterrupt:
        print("\n[Gateway] Program stopped by user.")
    finally:
        client.loop_stop()
        if ser and ser.is_open:
            ser.close()

if __name__ == "__main__":
    main()