#include "serial_gateway_task.h"
#include "global.h"
#include "ble_relay_task.h"
#include "espnow_task.h"

// Ánh xạ tên thiết bị từ gateway.py sang chỉ số Relay (0..3) và mã lệnh BLE
static int mapDeviceToRelayIndex(const String &device) {
    if (device == "fan")   return 0; // Relay 1: Quạt đối lưu
    if (device == "vent")  return 1; // Relay 2: Quạt hút thông gió
    if (device == "shade") return 2; // Relay 3: Màn che nắng
    if (device == "mist")  return 3; // Relay 4: Máy bơm phun sương
    return -1;
}

static void applyRelayCommand(int idx, bool state) {
    if (idx < 0 || idx >= NUM_RELAYS) return;
    setRelay((uint8_t)idx, state);

    // Nếu YoloUNO Hub đang kết nối BLE với bo Relay ESP32-C3, chuyển tiếp lệnh qua BLE
    if (isBleConnected()) {
        char bleCmd[12];
        snprintf(bleCmd, sizeof(bleCmd), "%d_%s", idx + 1, state ? "ON" : "OFF");
        bleSendRelayCommand(bleCmd);
    }

    // Đồng thời gửi tức thì qua ESP-NOW (nếu ESP-NOW Sender đang chạy)
    espnowSendCurrentRelays(glob_temperature, glob_humidity);
}

// Trích xuất giá trị chuỗi cho khóa JSON đơn giản: "key": "value"
static String extractJsonString(const String &json, const char *key) {
    String pattern = String("\"") + key + "\"";
    int kPos = json.indexOf(pattern);
    if (kPos < 0) return "";
    int colon = json.indexOf(':', kPos + pattern.length());
    if (colon < 0) return "";
    int q1 = json.indexOf('"', colon + 1);
    if (q1 < 0) return "";
    int q2 = json.indexOf('"', q1 + 1);
    if (q2 < 0) return "";
    return json.substring(q1 + 1, q2);
}

// Trích xuất giá trị bool/int cho khóa JSON: "state": 1 | 0 | true | false
static int extractJsonState(const String &json, const char *key) {
    String pattern = String("\"") + key + "\"";
    int kPos = json.indexOf(pattern);
    if (kPos < 0) return -1;
    int colon = json.indexOf(':', kPos + pattern.length());
    if (colon < 0) return -1;
    String rest = json.substring(colon + 1);
    rest.trim();
    if (rest.startsWith("1") || rest.startsWith("true"))  return 1;
    if (rest.startsWith("0") || rest.startsWith("false")) return 0;
    return -1;
}

static void handleSerialLine(String line) {
    line.trim();
    if (line.length() == 0) return;

    // 1. Lệnh JSON chuẩn từ Gateway_Cloud_AI/gateway.py:
    //    {"cmd": "setRelay", "device": "fan", "state": 1}
    if (line.startsWith("{") && line.endsWith("}")) {
        String cmd = extractJsonString(line, "cmd");
        if (cmd == "setRelay") {
            String device = extractJsonString(line, "device");
            int st = extractJsonState(line, "state");
            if (device == "all" && st >= 0) {
                setAllRelays(st == 1);
                if (isBleConnected()) bleSendRelayCommand(st == 1 ? "ALL_ON" : "ALL_OFF");
                espnowSendCurrentRelays(glob_temperature, glob_humidity);
                Serial.printf("[GatewayCmd] all -> %s\n", st ? "ON" : "OFF");
            } else {
                int idx = mapDeviceToRelayIndex(device);
                if (idx >= 0 && st >= 0) {
                    applyRelayCommand(idx, st == 1);
                    Serial.printf("[GatewayCmd] %s -> %s\n", device.c_str(), st ? "ON" : "OFF");
                } else {
                    Serial.printf("[GatewayCmd] Invalid setRelay payload: %s\n", line.c_str());
                }
            }
        }
        return;
    }

    // 2. Hỗ trợ lệnh text nhanh qua Serial Monitor (vd: 1_ON, 4_OFF, ALL_OFF)
    if (line == "ALL_ON")       { setAllRelays(true);  if (isBleConnected()) bleSendRelayCommand("ALL_ON");  espnowSendCurrentRelays(glob_temperature, glob_humidity); }
    else if (line == "ALL_OFF") { setAllRelays(false); if (isBleConnected()) bleSendRelayCommand("ALL_OFF"); espnowSendCurrentRelays(glob_temperature, glob_humidity); }
    else if (line.length() >= 4 && line.charAt(1) == '_' && isDigit(line.charAt(0))) {
        int idx = (line.charAt(0) - '1');
        if (line.endsWith("_ON"))       applyRelayCommand(idx, true);
        else if (line.endsWith("_OFF")) applyRelayCommand(idx, false);
    }
}

void serial_gateway_task(void *pvParameters) {
    Serial.println("[SerialGateway] Task started (JSON telemetry every 3s + instant relay sync + RPC listener).");
    String rxBuffer = "";
    TickType_t lastSend = 0;
    bool prevRelayStates[NUM_RELAYS] = {false, false, false, false};

    while (1) {
        // Đọc liên tục các dòng lệnh từ PC Gateway
        while (Serial.available() > 0) {
            char c = (char)Serial.read();
            if (c == '\n' || c == '\r') {
                if (rxBuffer.length() > 0) {
                    handleSerialLine(rxBuffer);
                    rxBuffer = "";
                }
            } else if (rxBuffer.length() < 256) {
                rxBuffer += c;
            }
        }

        // Gửi đồng bộ tức thì (<50ms) khi trạng thái Relay thay đổi (vd: từ Web 192.168.4.1)
        bool relayChanged = false;
        for (int i = 0; i < NUM_RELAYS; i++) {
            if (glob_relay_states[i] != prevRelayStates[i]) {
                prevRelayStates[i] = glob_relay_states[i];
                relayChanged = true;
            }
        }
        if (relayChanged) {
            Serial.printf(
                "{\"relay_sync\":1,\"fan\":%d,\"vent\":%d,\"shade\":%d,\"mist\":%d}\n",
                glob_relay_states[0] ? 1 : 0,
                glob_relay_states[1] ? 1 : 0,
                glob_relay_states[2] ? 1 : 0,
                glob_relay_states[3] ? 1 : 0
            );
        }

        // Gửi gói JSON telemetry mỗi 3 giây cho gateway.py
        TickType_t now = xTaskGetTickCount();
        if (now - lastSend >= pdMS_TO_TICKS(3000)) {
            lastSend = now;
            // Ưu tiên gửi giá trị sạch (selected) do TinyML 5-mẫu quyết định
            float outT = (glob_clean_temperature > 0.0f) ? glob_clean_temperature : glob_temperature;
            float outH = (glob_clean_humidity > 0.0f) ? glob_clean_humidity : glob_humidity;
            Serial.printf(
                "{\"temperature\":%.1f,\"humidity\":%.1f,\"source\":\"node_hub\",\"signal_status\":\"%s\",\"light_state\":\"%s\",\"light_conf\":%.2f,\"fan\":%d,\"vent\":%d,\"shade\":%d,\"mist\":%d}\n",
                outT,
                outH,
                glob_signal_status.c_str(),
                glob_tinyml_label.c_str(),
                glob_tinyml_conf,
                glob_relay_states[0] ? 1 : 0,
                glob_relay_states[1] ? 1 : 0,
                glob_relay_states[2] ? 1 : 0,
                glob_relay_states[3] ? 1 : 0
            );
        }

        vTaskDelay(pdMS_TO_TICKS(50));
    }
}
