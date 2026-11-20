# Local IoT Gateway, Forecasting and Agronomist Assistant

Gateway module of the Smart Greenhouse Microclimate Station (IoT course project, semester 261). It runs on a PC next to the greenhouse, collects sensor data, forecasts the next hour, forwards everything to CoreIOT, and serves a local monitoring and control interface.

| Code | Feature | Where |
|------|---------|-------|
| T08 | Local IoT Gateway: aggregates data, sends it to CoreIOT, receives RPC commands and drives the relays | `gateway.py` |
| T09 | AI on the gateway: one-hour temperature forecast and forecast VPD | `ai_forecast.py`, `gateway.py` |
| T10 | Local monitoring and control interface | `app_streamlit.py` |
| T11, T12, T13 | CoreIOT dashboard, RuleChain, alert notifications | `root_rule_chain.json` and the CoreIOT dashboard |
| N01 | LLM agronomist assistant (Gemini) | `app_streamlit.py` |
| N06 | Events detected and recorded (relay changes, VPD zone changes, forecast alerts) | `gateway.py` writes `events.jsonl`, shown in the Event log |

## 1. Directory structure

```text
Gateway_Cloud_AI/
├── ai_forecast.py        # Linear regression forecast (1 h ahead) and VPD calculation
├── gateway.py            # Serial/mock input -> AI -> MQTT to CoreIOT; RPC handler; event and history logging
├── app_streamlit.py      # Local dashboard, manual relay control, event log, Gemini assistant
├── requirements.txt      # Python dependencies
├── root_rule_chain.json  # Exported CoreIOT RuleChain (VPD calculation, alerts, proactive RPC)
├── .env                  # Your secrets (not committed)
└── .gitignore

# Created automatically at runtime (do not commit)
├── latest_state.json     # Latest reading, relay states, gateway status (read by the UI)
├── history.csv           # Reading history for the trend charts
├── events.jsonl          # Event log
└── commands/             # Manual relay commands from the UI, consumed by the gateway
```

## 2. Requirements

- Python 3.9 or newer
- A CoreIOT device and its access token
- A Google Gemini API key
- Optional: YoloUNO Central Hub connected over USB (the gateway can run in mock mode without it)

Suggested `requirements.txt`:

```text
streamlit>=1.37
python-dotenv
google-genai
paho-mqtt<2.0
pyserial
scikit-learn
numpy
pandas
altair
```

Notes:
- `streamlit>=1.37` is needed for the auto-refreshing panels. Older versions still run, but the dashboard will not refresh by itself.
- `paho-mqtt` must be below 2.0 because `gateway.py` uses the 1.x callback style.

Install:

```bash
cd Gateway_Cloud_AI
pip install -r requirements.txt
```

## 3. Configuration

### `.env`

Create `Gateway_Cloud_AI/.env`:

```text
GEMINI_API_KEY=your_google_gemini_api_key
# Optional. Defaults to gemini-3.8-flash. Set it if Google renames or retires the model.
GEMINI_MODEL=gemini-3.8-flash
```

### `gateway.py`

| Setting | Meaning |
|---------|---------|
| `ACCESS_TOKEN` | CoreIOT device access token |
| `MOCK_SERIAL` | `True` generates simulated readings (no hardware needed). `False` reads JSON lines from the YoloUNO over USB |
| `SERIAL_PORT` | COM port of the YoloUNO, for example `COM3` on Windows or `/dev/ttyUSB0` on Linux |
| `BAUD_RATE` | Serial speed, `115200` |

Do not commit a real `ACCESS_TOKEN`. Replace it with a placeholder before pushing, or move it to `.env`.

## 4. Run

Open two terminals in `Gateway_Cloud_AI/`. Both must run from this folder because they share files here.

```bash
# Terminal 1: gateway and AI forecaster
python gateway.py

# Terminal 2: local interface and assistant
streamlit run app_streamlit.py
```

Open http://localhost:8501.

## 5. Using the interface

- **Status bar:** last update time, CoreIOT connection state, input source (mock or serial), auto-refresh toggle (every 5 s) and a Refresh now button. A red notice appears if no new data has arrived for over a minute.
- **Readings and VPD scale:** current values, one-hour forecast, and where VPD sits against the Too low / Low / Optimal / High / Stress bands.
- **Trend:** last 90 readings of temperature and VPD, with the forecast line.
- **Actuators:** shows fan and misting pump state. Turn on / Turn off sends a command through the gateway to the relay board. CoreIOT rules can change the state again afterwards.
- **Event log:** latest 10 events, such as relay changes (with source: dashboard or CoreIOT), VPD zone changes, forecast crossing 1.5 kPa, and CoreIOT connection changes.
- **Agronomist assistant:** ask about the readings or recent events. Answers use the latest sensor data and recent events as context.

## 6. How the parts connect

```text
Sensors / YoloUNO ──serial──> gateway.py ──MQTT telemetry──> CoreIOT (dashboard, RuleChain, alerts)
                                  │  ▲                              │
                                  │  └──────── RPC setRelay ────────┘
                                  ├─ latest_state.json, history.csv, events.jsonl ──> app_streamlit.py
                                  └─ <── commands/*.json (manual relay switch) ────── app_streamlit.py
```

## 7. CoreIOT setup

1. Create a device and copy its access token into `ACCESS_TOKEN`.
2. Import `root_rule_chain.json` under Rule chains, update the Telegram bot token and `chat_id` in the alert nodes, and assign the rule chain to the device profile.
3. Build or import the dashboard (widgets for temperature, humidity, VPD, forecast, and relay switches that call `setRelay`).

## 8. Troubleshooting

| Problem | Fix |
|---------|-----|
| `404 NOT_FOUND` from Gemini | The model name is retired. Set `GEMINI_MODEL` in `.env` |
| "GEMINI_API_KEY is missing" | Add the key to `.env` and restart Streamlit |
| Interface shows "No new data" | `gateway.py` is not running, or not running in the same folder |
| No trend charts | The gateway needs to record a few readings first |
| Relay switch does nothing | Check that `gateway.py` is running. With `MOCK_SERIAL = False`, check the COM port |
| `mqtt.Client()` error | Install `paho-mqtt<2.0` |

## 9. Use of AI tools

AI tools were used to assist with the Streamlit interface and documentation. The gateway logic, forecasting and CoreIOT configuration were written and tested by the author. Adjust this paragraph to match what your group reports.