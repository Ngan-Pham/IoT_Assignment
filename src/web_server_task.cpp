#include "web_server_task.h"
#include "ble_relay_task.h"
#include <WiFi.h>
#include <WebServer.h>

// Tên Wi-Fi và Mật khẩu Access Point do bo mạch tự phát
static const char *ap_ssid = "YoloUNO_Greenhouse_Hub";
static const char *ap_pass = "12345678";

static WebServer server(80);

// Giao diện Web HTML + CSS + JS hiện đại điều khiển 4 kênh Relay & Giám sát nhiệt ẩm
static const char INDEX_HTML[] PROGMEM = R"rawliteral(
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Trạm Giám Sát & Điều Khiển 4 Relay - Nhà Kính</title>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; }
    body { background: #f0f2f5; display: flex; flex-direction: column; align-items: center; padding: 15px; }
    .card-container { width: 100%; max-width: 520px; background: white; border-radius: 16px; box-shadow: 0 10px 25px rgba(0,0,0,0.08); padding: 20px; margin-top: 10px; }
    h2 { color: #1e293b; text-align: center; margin-bottom: 4px; font-size: 20px; }
    .badge { display: block; width: fit-content; margin: 0 auto 16px; background: #e0e7ff; color: #4338ca; padding: 4px 12px; border-radius: 20px; font-size: 12px; font-weight: 600; }
    .grid-metrics { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-bottom: 18px; }
    .metric-box { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 12px; padding: 12px; text-align: center; }
    .metric-title { font-size: 11px; color: #64748b; text-transform: uppercase; font-weight: 600; letter-spacing: 0.5px; }
    .metric-val { font-size: 26px; font-weight: bold; margin-top: 4px; }
    .temp-val { color: #ef4444; }
    .hum-val { color: #0284c7; }
    
    .section-title { font-size: 14px; font-weight: bold; color: #334155; margin: 15px 0 10px; border-bottom: 2px solid #e2e8f0; padding-bottom: 5px; }
    .relay-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-bottom: 14px; }
    .relay-item { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px; padding: 12px; text-align: center; }
    .relay-name { font-size: 13px; font-weight: 600; color: #1e293b; margin-bottom: 2px; }
    .relay-gpio { font-size: 11px; color: #64748b; margin-bottom: 8px; }
    .status-badge { display: inline-block; padding: 4px 10px; border-radius: 14px; font-weight: bold; font-size: 11px; margin-bottom: 8px; }
    .badge-off { background: #fee2e2; color: #dc2626; }
    .badge-on { background: #dcfce7; color: #16a34a; }
    
    .btn-group { display: flex; gap: 6px; }
    button { flex: 1; padding: 8px; border: none; border-radius: 6px; font-size: 12px; font-weight: 600; cursor: pointer; transition: all 0.2s; }
    .btn-on { background: #16a34a; color: white; }
    .btn-on:hover { background: #15803d; }
    .btn-off { background: #dc2626; color: white; }
    .btn-off:hover { background: #b91c1c; }
    
    .all-controls { display: flex; gap: 10px; margin-top: 10px; }
    .btn-all-on { background: #0284c7; color: white; padding: 10px; font-size: 13px; }
    .btn-all-on:hover { background: #0369a1; }
    .btn-all-off { background: #475569; color: white; padding: 10px; font-size: 13px; }
    .btn-all-off:hover { background: #334155; }
    
    .footer-note { text-align: center; color: #94a3b8; font-size: 11px; margin-top: 14px; }
  </style>
</head>
<body>
  <div class="card-container">
    <h2>Hệ Thống Vi Khí Hậu Nhà Kính</h2>
    <span class="badge">Trạm Trung Tâm - Điều Khiển 4 Kênh Relay</span>

    <div class="grid-metrics">
      <div class="metric-box">
        <div class="metric-title">Nhiệt Độ</div>
        <div class="metric-val temp-val"><span id="temp">--</span> °C</div>
      </div>
      <div class="metric-box">
        <div class="metric-title">Độ Ẩm</div>
        <div class="metric-val hum-val"><span id="hum">--</span> %</div>
      </div>
    </div>

    <div class="section-title">ĐIỀU KHIỂN 4 KÊNH RELAY THỰC TẾ</div>
    <div class="relay-grid">
      <!-- Relay 1 -->
      <div class="relay-item">
        <div class="relay-name">Relay 1: Quạt Đối Lưu</div>
        <div class="relay-gpio">GPIO 4</div>
        <div><span id="badge1" class="status-badge badge-off">ĐANG TẮT</span></div>
        <div class="btn-group">
          <button class="btn-on" onclick="controlRelay(1, 'on')">BẬT</button>
          <button class="btn-off" onclick="controlRelay(1, 'off')">TẮT</button>
        </div>
      </div>

      <!-- Relay 2 -->
      <div class="relay-item">
        <div class="relay-name">Relay 2: Quạt Hút Gió</div>
        <div class="relay-gpio">GPIO 5</div>
        <div><span id="badge2" class="status-badge badge-off">ĐANG TẮT</span></div>
        <div class="btn-group">
          <button class="btn-on" onclick="controlRelay(2, 'on')">BẬT</button>
          <button class="btn-off" onclick="controlRelay(2, 'off')">TẮT</button>
        </div>
      </div>

      <!-- Relay 3 -->
      <div class="relay-item">
        <div class="relay-name">Relay 3: Màn Che Nắng</div>
        <div class="relay-gpio">GPIO 6</div>
        <div><span id="badge3" class="status-badge badge-off">ĐANG TẮT</span></div>
        <div class="btn-group">
          <button class="btn-on" onclick="controlRelay(3, 'on')">BẬT</button>
          <button class="btn-off" onclick="controlRelay(3, 'off')">TẮT</button>
        </div>
      </div>

      <!-- Relay 4 -->
      <div class="relay-item">
        <div class="relay-name">Relay 4: Máy Bơm Sương</div>
        <div class="relay-gpio">GPIO 7</div>
        <div><span id="badge4" class="status-badge badge-off">ĐANG TẮT</span></div>
        <div class="btn-group">
          <button class="btn-on" onclick="controlRelay(4, 'on')">BẬT</button>
          <button class="btn-off" onclick="controlRelay(4, 'off')">TẮT</button>
        </div>
      </div>
    </div>

    <div class="all-controls">
      <button class="btn-all-on" onclick="controlAll('on')">BẬT TẤT CẢ RELAY</button>
      <button class="btn-all-off" onclick="controlAll('off')">TẮT TẤT CẢ RELAY</button>
    </div>

    <p class="footer-note">● Dữ liệu tự động đồng bộ thời gian thực mỗi 1.5 giây</p>
  </div>

  <script>
    function controlRelay(ch, state) {
      fetch('/relay?ch=' + ch + '&state=' + state)
        .then(res => res.json())
        .then(data => updateUI(data))
        .catch(err => console.error(err));
    }

    function controlAll(state) {
      fetch('/relay?ch=all&state=' + state)
        .then(res => res.json())
        .then(data => updateUI(data))
        .catch(err => console.error(err));
    }

    function updateBadge(id, isOn) {
      const el = document.getElementById(id);
      if (isOn) {
        el.innerText = "ĐANG BẬT";
        el.className = "status-badge badge-on";
      } else {
        el.innerText = "ĐANG TẮT";
        el.className = "status-badge badge-off";
      }
    }

    function updateUI(data) {
      document.getElementById('temp').innerText = (data.temp !== undefined && data.temp >= 0) ? data.temp.toFixed(1) : '--';
      document.getElementById('hum').innerText = (data.hum !== undefined && data.hum >= 0) ? data.hum.toFixed(1) : '--';
      
      if (data.relays && data.relays.length >= 4) {
        updateBadge('badge1', data.relays[0]);
        updateBadge('badge2', data.relays[1]);
        updateBadge('badge3', data.relays[2]);
        updateBadge('badge4', data.relays[3]);
      }
    }

    setInterval(() => {
      fetch('/data')
        .then(res => res.json())
        .then(data => updateUI(data))
        .catch(err => console.error(err));
    }, 1500);
  </script>
</body>
</html>
)rawliteral";

static void handleRoot() {
  server.send(200, "text/html", INDEX_HTML);
}

static void handleData() {
  String json = "{";
  json += "\"temp\":" + String(glob_temperature, 1) + ",";
  json += "\"hum\":" + String(glob_humidity, 1) + ",";
  json += "\"relay\":" + String(glob_relay_states[0] ? "true" : "false") + ",";
  json += "\"relays\":[";
  for (int i = 0; i < NUM_RELAYS; i++) {
    json += (glob_relay_states[i] ? "true" : "false");
    if (i < NUM_RELAYS - 1) json += ",";
  }
  json += "]}";
  server.send(200, "application/json", json);
}

static void handleRelay() {
  String stateStr = server.hasArg("state") ? server.arg("state") : "";
  bool turnOn = (stateStr == "on");

  if (server.hasArg("ch")) {
    String chStr = server.arg("ch");
    if (chStr == "all") {
      setAllRelays(turnOn);
      bleSendRelayCommand(turnOn ? "ALL_ON" : "ALL_OFF");
    } else {
      int ch = chStr.toInt();
      if (ch >= 1 && ch <= NUM_RELAYS) {
        setRelay(ch - 1, turnOn);
        String bleCmd = String(ch) + (turnOn ? "_ON" : "_OFF");
        bleSendRelayCommand(bleCmd.c_str());
      }
    }
  } else if (server.hasArg("state")) {
    // Tương thích ngược: mặc định điều khiển relay 1
    setRelay(0, turnOn);
    bleSendRelayCommand(turnOn ? "1_ON" : "1_OFF");
  }

  handleData();
}

void web_server_task(void *pvParameters) {
  Serial.println("[Web Server] Dang khoi tao Access Point...");
  WiFi.mode(WIFI_AP);
  WiFi.softAP(ap_ssid, ap_pass);

  IPAddress IP = WiFi.softAPIP();
  Serial.print("[Web Server] Access Point da bat! SSID: ");
  Serial.println(ap_ssid);
  Serial.print("[Web Server] Dia chi truy cap Web: http://");
  Serial.println(IP);

  // Routing
  server.on("/", HTTP_GET, handleRoot);
  server.on("/data", HTTP_GET, handleData);
  server.on("/relay", HTTP_GET, handleRelay);

  server.begin();
  Serial.println("[Web Server] Server cong 80 da san sang ho tro dieu khien 4 Relay!");

  while (1) {
    server.handleClient();
    vTaskDelay(pdMS_TO_TICKS(10));
  }
}
