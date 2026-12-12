#include "web_server_task.h"
#include "ble_relay_task.h"
#include "espnow_task.h"
#include "global.h"
#include <WiFi.h>
#include <WebServer.h>

// Tên Wi-Fi và Mật khẩu Access Point do bo Yolo:UNO tự phát
static const char *ap_ssid = "YoloUNO_Greenhouse_Hub";
static const char *ap_pass = "12345678";

static WebServer server(80);

// Giao diện Web On-device thiết kế đồng bộ theo Greenhouse Gateway (app_streamlit.py)
static const char INDEX_HTML[] PROGMEM = R"rawliteral(
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Greenhouse Gateway</title>
  <style>
    :root {
      --bg: #F4F6F5;
      --panel: #FFFFFF;
      --ink: #16231D;
      --muted: #62706A;
      --line: #DCE2DF;
      --accent: #1F5C4A;
      --ok: #2F7D5B;
      --warn: #A8741A;
      --bad: #B23A32;
      --off: #9AA5A0;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: system-ui, -apple-system, 'Segoe UI', sans-serif;
      background: var(--bg);
      color: var(--ink);
      padding: 20px 16px 36px;
    }
    .wrap { max-width: 920px; margin: 0 auto; }

    /* Header */
    .hdr { display: flex; justify-content: space-between; align-items: flex-end; gap: 12px; flex-wrap: wrap; margin-bottom: 14px; }
    .gh-title { font-size: 1.85rem; font-weight: 600; letter-spacing: -0.01em; }
    .gh-sub { color: var(--muted); font-size: 0.92rem; margin-top: 3px; }
    .hdr-right { display: flex; align-items: center; gap: 14px; font-size: 0.84rem; color: var(--muted); }
    .conn { display: inline-flex; align-items: center; gap: 6px; font-weight: 500; }
    .conn.up { color: var(--ok); }
    .conn.down { color: var(--bad); }
    .dot { width: 8px; height: 8px; border-radius: 50%; background: var(--off); display: inline-block; }
    .conn.up .dot { background: var(--ok); box-shadow: 0 0 0 3px rgba(47,125,91,.18); }
    .conn.down .dot { background: var(--bad); }

    /* Panels */
    .panel { background: var(--panel); border: 1px solid var(--line); border-radius: 6px; margin-bottom: 14px; }

    /* Status banner */
    .status { display: flex; justify-content: space-between; align-items: center; gap: 12px; padding: 14px 18px; border-left: 4px solid var(--ok); flex-wrap: wrap; }
    .status.watch { border-left-color: var(--warn); }
    .status.alert { border-left-color: var(--bad); }
    .s-head { font-weight: 600; font-size: 1rem; }
    .s-body { color: var(--muted); font-size: 0.88rem; margin-top: 2px; }
    .ml-badge { font-size: 0.8rem; font-weight: 600; padding: 4px 10px; border-radius: 999px; background: #E9EFEC; color: var(--accent); }

    /* Readings */
    .readings { display: grid; grid-template-columns: repeat(3, 1fr); }
    .reading { padding: 16px 20px; }
    .reading + .reading { border-left: 1px solid var(--line); }
    .r-label { color: var(--muted); font-size: 0.85rem; }
    .r-value { font-size: 2.1rem; font-weight: 500; letter-spacing: -0.02em; font-variant-numeric: tabular-nums; margin-top: 4px; }
    .r-value span { font-size: 0.95rem; font-weight: 400; color: var(--muted); margin-left: 4px; }

    /* VPD scale */
    .vpd { padding: 16px 20px; }
    .vpd-head { display: flex; justify-content: space-between; font-size: 0.88rem; color: var(--muted); }
    .vpd-head b { color: var(--ink); }
    .vpd-track { position: relative; margin: 24px 0 18px; height: 26px; display: flex; border-radius: 3px; }
    .vpd-band { height: 100%; display: flex; align-items: center; justify-content: center; font-size: 0.72rem; color: #25332D; white-space: nowrap; overflow: hidden; }
    .vpd-band:first-child { border-radius: 3px 0 0 3px; }
    .vpd-band:last-child { border-radius: 0 3px 3px 0; }
    .mk { position: absolute; top: -6px; bottom: -6px; width: 0; border-left: 2px solid var(--ink); transition: left 0.4s ease; }
    .mk span { position: absolute; left: 0; top: -19px; transform: translateX(-50%); white-space: nowrap; font-size: 0.76rem; font-weight: 600; }
    .vpd-scale { display: flex; justify-content: space-between; color: var(--muted); font-size: 0.74rem; }

    /* Section title */
    .gh-h { font-size: 1.08rem; font-weight: 600; margin: 18px 0 8px; display: flex; justify-content: space-between; align-items: center; }

    /* Actuators */
    .act { display: flex; justify-content: space-between; align-items: center; padding: 13px 18px; gap: 12px; flex-wrap: wrap; }
    .act + .act { border-top: 1px solid var(--line); }
    .a-name { font-weight: 500; font-size: 0.95rem; }
    .a-desc { color: var(--muted); font-size: 0.82rem; margin-top: 2px; }
    .act-right { display: flex; align-items: center; gap: 12px; }
    .pill { display: inline-flex; align-items: center; gap: 6px; font-size: 0.84rem; font-weight: 500; min-width: 64px; }
    .pill.on { color: var(--ok); }
    .pill.on .dot { background: var(--ok); box-shadow: 0 0 0 3px rgba(47,125,91,.18); }
    .pill.off { color: var(--muted); }
    .btn-grp { display: flex; gap: 6px; }
    button {
      border: 1px solid var(--line);
      background: var(--panel);
      color: var(--ink);
      border-radius: 6px;
      font-size: 0.82rem;
      font-weight: 500;
      padding: 6px 12px;
      cursor: pointer;
    }
    button:hover { border-color: var(--accent); color: var(--accent); }
    button.btn-on-active { background: var(--accent); border-color: var(--accent); color: #fff; }
    .foot { color: var(--muted); font-size: 0.8rem; text-align: center; margin-top: 14px; }

    @media (max-width: 700px) {
      .readings { grid-template-columns: 1fr; }
      .reading + .reading { border-left: none; border-top: 1px solid var(--line); }
    }
  </style>
</head>
<body>
  <div class="wrap">
    <div class="hdr">
      <div>
        <h1 class="gh-title">Greenhouse Gateway</h1>
        <div class="gh-sub">YoloUNO On-device Hub · Wi-Fi AP Rescue Mode</div>
      </div>
      <div class="hdr-right">
        <span id="bleConn" class="conn down"><span class="dot"></span>BLE Relay</span>
        <span>Updated <b id="ts">--:--:--</b></span>
      </div>
    </div>

    <div id="statusBox" class="panel status">
      <div>
        <div class="s-head" id="sHead">Microclimate Normal</div>
        <div class="s-body" id="sBody">Waiting for sensor readings from DHT20...</div>
      </div>
      <span class="ml-badge" id="mlBadge">TinyML: Normal</span>
    </div>

    <div class="panel readings">
      <div class="reading">
        <div class="r-label">Temperature</div>
        <div class="r-value"><span id="temp" style="font-size:inherit;color:inherit;margin:0">--</span><span>&deg;C</span></div>
      </div>
      <div class="reading">
        <div class="r-label">Humidity</div>
        <div class="r-value"><span id="hum" style="font-size:inherit;color:inherit;margin:0">--</span><span>%</span></div>
      </div>
      <div class="reading">
        <div class="r-label">VPD (Calculated)</div>
        <div class="r-value"><span id="vpd" style="font-size:inherit;color:inherit;margin:0">--</span><span>kPa</span></div>
      </div>
    </div>

    <div class="panel vpd">
      <div class="vpd-head">
        <span>Vapor Pressure Deficit (VPD)</span>
        <b id="vpdZone">--</b>
      </div>
      <div class="vpd-track">
        <div class="vpd-band" style="width:16%;background:#B9C9D3">Too low</div>
        <div class="vpd-band" style="width:16%;background:#CFDFC9">Low</div>
        <div class="vpd-band" style="width:16%;background:#7FB096">Optimal</div>
        <div class="vpd-band" style="width:12%;background:#E8D192">High</div>
        <div class="vpd-band" style="width:40%;background:#DB9A8C">Stress</div>
        <div id="vpdMk" class="mk" style="left:40%"><span id="vpdMkTxt">--</span></div>
      </div>
      <div class="vpd-scale">
        <span>0.0</span><span>0.4</span><span>0.8</span><span>1.2</span><span>1.5</span><span>2.5 kPa</span>
      </div>
    </div>

    <div class="gh-h">
      <span>Actuators &amp; Manual Control</span>
      <div class="btn-grp">
        <button onclick="controlAll('on')">All ON</button>
        <button onclick="controlAll('off')">All OFF</button>
      </div>
    </div>

    <div class="panel">
      <div class="act">
        <div><div class="a-name">Relay 1 · Circulation Fan</div><div class="a-desc">GPIO 4 · Canopy airflow &amp; pre-cooling</div></div>
        <div class="act-right">
          <span id="p1" class="pill off"><span class="dot"></span>OFF</span>
          <div class="btn-grp">
            <button onclick="controlRelay(1,'on')">ON</button>
            <button onclick="controlRelay(1,'off')">OFF</button>
          </div>
        </div>
      </div>
      <div class="act">
        <div><div class="a-name">Relay 2 · Ventilation Fan</div><div class="a-desc">GPIO 5 · Exhaust heat &amp; excess humidity</div></div>
        <div class="act-right">
          <span id="p2" class="pill off"><span class="dot"></span>OFF</span>
          <div class="btn-grp">
            <button onclick="controlRelay(2,'on')">ON</button>
            <button onclick="controlRelay(2,'off')">OFF</button>
          </div>
        </div>
      </div>
      <div class="act">
        <div><div class="a-name">Relay 3 · Shade Screen</div><div class="a-desc">GPIO 6 · Solar radiation protection</div></div>
        <div class="act-right">
          <span id="p3" class="pill off"><span class="dot"></span>OFF</span>
          <div class="btn-grp">
            <button onclick="controlRelay(3,'on')">ON</button>
            <button onclick="controlRelay(3,'off')">OFF</button>
          </div>
        </div>
      </div>
      <div class="act">
        <div><div class="a-name">Relay 4 · Misting Pump</div><div class="a-desc">GPIO 7 · Pulsed misting &amp; VPD recovery</div></div>
        <div class="act-right">
          <span id="p4" class="pill off"><span class="dot"></span>OFF</span>
          <div class="btn-grp">
            <button onclick="controlRelay(4,'on')">ON</button>
            <button onclick="controlRelay(4,'off')">OFF</button>
          </div>
        </div>
      </div>
    </div>

    <div class="foot">Auto-refreshing every 1.5s · Synced with local relays &amp; BLE Relay Node</div>
  </div>

  <script>
    function calcVpd(t, h) {
      const svp = 0.61078 * Math.exp((17.27 * t) / (t + 237.3));
      return Math.max(0, svp * (1 - h / 100.0));
    }
    function vpdZoneName(v) {
      if (v < 0.4) return "Too low (Fungal risk)";
      if (v < 0.8) return "Low";
      if (v <= 1.2) return "Optimal";
      if (v <= 1.5) return "High";
      return "Stress (Pre-cooling needed)";
    }
    function setPill(id, on) {
      const el = document.getElementById(id);
      el.className = "pill " + (on ? "on" : "off");
      el.innerHTML = '<span class="dot"></span>' + (on ? "ON" : "OFF");
    }
    function updateUI(data) {
      const t = (data.temp !== undefined) ? data.temp : 0;
      const h = (data.hum !== undefined) ? data.hum : 0;
      document.getElementById('temp').innerText = t.toFixed(1);
      document.getElementById('hum').innerText = h.toFixed(1);

      const vpd = calcVpd(t, h);
      document.getElementById('vpd').innerText = vpd.toFixed(2);
      document.getElementById('vpdZone').innerText = vpdZoneName(vpd);
      const pct = Math.min(100, Math.max(0, (vpd / 2.5) * 100));
      document.getElementById('vpdMk').style.left = pct.toFixed(1) + "%";
      document.getElementById('vpdMkTxt').innerText = vpd.toFixed(2);

      const ml = data.tinyml || "Normal";
      document.getElementById('mlBadge').innerText = "TinyML: " + ml;
      const box = document.getElementById('statusBox');
      if (ml === "Heat_Stress" || vpd > 1.5) {
        box.className = "panel status alert";
        document.getElementById('sHead').innerText = "Alert: Heat / VPD Stress";
        document.getElementById('sBody').innerText = "High temperature or VPD > 1.5 kPa detected. Pre-cooling recommended.";
      } else if (ml === "High_Humidity_Fungus" || vpd < 0.4) {
        box.className = "panel status watch";
        document.getElementById('sHead').innerText = "Watch: High Humidity / Fungus Risk";
        document.getElementById('sBody').innerText = "Air near saturation. Ventilation fan recommended to prevent condensation.";
      } else {
        box.className = "panel status";
        document.getElementById('sHead').innerText = "Microclimate Normal";
        document.getElementById('sBody').innerText = "Temperature, humidity, and VPD are within safe greenhouse bounds.";
      }

      const bleEl = document.getElementById('bleConn');
      bleEl.className = "conn " + (data.ble ? "up" : "down");

      if (data.relays && data.relays.length >= 4) {
        setPill('p1', data.relays[0]);
        setPill('p2', data.relays[1]);
        setPill('p3', data.relays[2]);
        setPill('p4', data.relays[3]);
      }
      document.getElementById('ts').innerText = new Date().toLocaleTimeString();
    }
    function controlRelay(ch, state) {
      fetch('/relay?ch=' + ch + '&state=' + state).then(r => r.json()).then(updateUI).catch(console.error);
    }
    function controlAll(state) {
      fetch('/relay?ch=all&state=' + state).then(r => r.json()).then(updateUI).catch(console.error);
    }
    function poll() {
      fetch('/data').then(r => r.json()).then(updateUI).catch(console.error);
    }
    poll();
    setInterval(poll, 1500);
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
  json += "\"tinyml\":\"" + glob_tinyml_label + "\",";
  json += "\"ble\":" + String(isBleConnected() ? "true" : "false") + ",";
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
    setRelay(0, turnOn);
    bleSendRelayCommand(turnOn ? "1_ON" : "1_OFF");
  }

  // Đồng bộ tức thì qua ESP-NOW sang bo 4-Relay
  espnowSendCurrentRelays(glob_temperature, glob_humidity);

  handleData();
}

void web_server_task(void *pvParameters) {
  Serial.println("[Web Server] Dang khoi tao Access Point...");
  // Bật WIFI_AP_STA trên Channel 1 để Web Server AP chạy song song với ESP-NOW
  WiFi.mode(WIFI_AP_STA);
  WiFi.softAP(ap_ssid, ap_pass, 1);

  IPAddress IP = WiFi.softAPIP();
  Serial.print("[Web Server] Access Point da bat! SSID: ");
  Serial.println(ap_ssid);
  Serial.print("[Web Server] Dia chi truy cap Web: http://");
  Serial.println(IP);

  server.on("/", HTTP_GET, handleRoot);
  server.on("/data", HTTP_GET, handleData);
  server.on("/relay", HTTP_GET, handleRelay);

  server.begin();
  Serial.println("[Web Server] Greenhouse Gateway UI san sang tai cong 80!");

  while (1) {
    server.handleClient();
    vTaskDelay(pdMS_TO_TICKS(10));
  }
}
