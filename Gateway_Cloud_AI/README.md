# Local IoT Gateway, Time-Series Forecasting & LLM Agronomist Copilot

This module implements the **Local IoT Gateway (T08)**, **AI Microclimate Forecasting (T09)**, **Local Monitoring & Control UI (T10)**, **CoreIOT Cloud Integration & RuleChain (T11, T12, T13)**, and **Agronomist AI Copilot (N01)** for the Smart Greenhouse Microclimate Station[cite: 1].

---

## 1. Directory Structure

```text
Gateway_Cloud_AI/
├── ai_forecast.py           # Linear Regression model for 1-hour temperature forecasting & VPD calculation
├── gateway.py               # Serial-to-MQTT bridge, telemetry forwarding, and CoreIOT RPC handler
├── app_streamlit.py         # Local Streamlit dashboard & Gemini-powered Agronomist AI Copilot
├── requirements.txt         # Required Python dependencies
├── dashboard_coreiot.json   # Exported CoreIOT Cloud dashboard configuration
├── rulechain_vpd.json       # Exported CoreIOT RuleChain (VPD alert & proactive RPC actuation)
└── .env.example             # Environment variable template
```

## 2. Prerequisites & Installation
Python Version: Python 3.9 or higher.

Install Dependencies:
Navigate to the Gateway_Cloud_AI directory and install the required packages:

cd Gateway_Cloud_AI
pip install -r requirements.txt

## 3. Configuration
Environment Variables (.env):
Create a .env file inside Gateway_Cloud_AI/ and add your Google Gemini API key:

GEMINI_API_KEY=your_google_gemini_api_key_here
Gateway Settings (gateway.py):
Open gateway.py and configure the following parameters:

ACCESS_TOKEN: Your CoreIOT device access token.

MOCK_SERIAL: Set to True for standalone simulation/testing without hardware, or False when connected to the YoloUNO Central Hub via USB.

SERIAL_PORT: Set to the corresponding COM port of the YoloUNO board (e.g., COM3 on Windows or /dev/ttyUSB0 on Linux).

## 4. Running the System
Open two separate terminal windows inside Gateway_Cloud_AI/:

Start the Local IoT Gateway & AI Forecaster:

python gateway.py
This script reads sensor telemetry, predicts temperature 1 hour ahead, calculates VPD, publishes data to CoreIOT Cloud, and listens for RPC commands (setRelay).

Launch the Local Streamlit UI & AI Copilot:

streamlit run app_streamlit.py
Access the local web interface at http://localhost:8501 to monitor real-time metrics, view actuator states, and interact with the AI Agronomist Copilot.

## 5. CoreIOT Cloud Setup
To reproduce the cloud configuration:

Import dashboard_coreiot.json into the Dashboards section on CoreIOT.

Import rulechain_vpd.json into Rule Chains, update the Telegram Bot Token and chat_id inside the Telegram alert nodes, and assign the RuleChain to your Device Profile.


---
