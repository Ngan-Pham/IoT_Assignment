# Smart Greenhouse Microclimate Station (IoT Assignment)

An end-to-end IoT monitoring, forecasting, and proactive actuation system for smart greenhouses, combining embedded firmware (**Yolo:UNO ESP32-S3** + **4-Channel Relay ESP32-C3/ESP32**), on-device **TinyML**, a local Python **AI Gateway** (`LinearRegression` 1-hour forecasting + VPD calculation), **CoreIOT Cloud** (RuleChain & OTA), and a **Streamlit + Gemini LLM** dashboard.

---

## Repository Structure

```text
├── src/ & include/         # PlatformIO firmware for Yolo:UNO Hub & 4-Channel Relay Node
├── TinyML/                 # 150-sample microclimate dataset & Edge Impulse guide
├── Gateway_Cloud_AI/       # Local Python Gateway, AI forecast, Streamlit UI & CoreIOT RuleChain
└── platformio.ini          # Multi-board PlatformIO build environments
```

---

## 1. Flashing Firmware for the Two Boards (PlatformIO)

Board selection is handled automatically by `platformio.ini` via build flags (`TARGET_BOARD_YOLO_UNO` and `TARGET_BOARD_RELAY_4CH`), so you do **not** need to manually edit `src/main.cpp` when switching boards.

### Board 1: Yolo:UNO Central Hub (`ESP32-S3`)
Runs DHT20 sensor reading, on-device TinyML classification, BLE Hub Client, on-device rescue Web Server, and USB Serial JSON telemetry/RPC.

1. Open the project folder in **VS Code** with the **PlatformIO** extension.
2. Connect the **Yolo:UNO (ESP32-S3)** board via USB.
3. In the bottom PlatformIO status bar, select environment **`env:yolo_uno`**.
4. Click **Upload (`→`)**.
5. **Important:** Close the PlatformIO **Serial Monitor** after checking logs so the COM port is free for `gateway.py`.

### Board 2: 4-Channel Relay Node (`YD-ESP32-C3` or `QSZNTEC ESP32`)
Runs the BLE Relay Server (`Greenhouse_Relay_Node`) and drives 4 relays on GPIO `4, 5, 6, 7`.

1. Connect the Relay board via USB.
2. In the bottom PlatformIO status bar, select:
   - **`env:esp32-c3-relay`** for **YD-ESP32-C3**, or
   - **`env:esp32-relay`** for **QSZNTEC ESP32**.
3. Click **Upload (`→`)**.
4. Once flashed, power the Relay board via USB/12V — it will automatically advertise over BLE and pair with the Yolo:UNO Hub.

### Optional: CoreIOT OTA Firmware Update (`Yolo:UNO #5`)
1. Set your Wi-Fi credentials and CoreIOT device token in `include/ota_task.h`.
2. Uncomment `#define RUN_OTA_UPDATE` in `src/main.cpp` and upload using `env:yolo_uno`.

---

## 2. Running the Local Gateway & Streamlit Dashboard

### First-Time Setup
1. Install Python dependencies:
   ```powershell
   python -m pip install -r .\Gateway_Cloud_AI\requirements.txt
   ```
2. Edit `Gateway_Cloud_AI/gateway.py`:
   - Set `MOCK_SERIAL = False` (or `True` to test without hardware).
   - Set `SERIAL_PORT = "COMx"` to match the Yolo:UNO COM port in **Windows Device Manager → Ports (COM & LPT)**.
   - Set `ACCESS_TOKEN` to your CoreIOT device token.
3. *(Optional, for Gemini Agronomist Assistant)* Create `Gateway_Cloud_AI/.env`:
   ```text
   GEMINI_API_KEY=your_google_gemini_api_key
   ```

### Quick Start
Double-click `Gateway_Cloud_AI/start_all.bat` or run from PowerShell:
```powershell
.\Gateway_Cloud_AI\start_all.bat
```
This launches both `python gateway.py` (Serial → AI forecast → CoreIOT MQTT) and `python -m streamlit run app_streamlit.py`.

---

## 3. Dashboards & Access Points

- **Local Streamlit Dashboard & AI Copilot:** `http://localhost:8501`
- **CoreIOT Cloud Dashboard:** `https://app.coreiot.io`
- **On-device Rescue Web UI (No Internet Required):** Connect to Wi-Fi **`YoloUNO_Greenhouse_Hub`** (password: `12345678`) and open `http://192.168.4.1`.
