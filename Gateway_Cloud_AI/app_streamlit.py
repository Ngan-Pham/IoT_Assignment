import os
import json
import streamlit as st
from dotenv import load_dotenv
from google import genai

load_dotenv()

st.set_page_config(page_title="Smart Greenhouse Local Gateway", page_icon="🌱", layout="wide")
st.title("🌱 Smart Microclimate Station & AI Agronomist Copilot (Local Gateway)")

STATE_FILE = "latest_state.json"

def load_state():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {
        "temperature": 29.0,
        "humidity": 65.0,
        "temp_predicted": 30.2,
        "vpd": 1.40,
        "vpd_predicted": 1.52,
        "relays": {"fan": False, "mist": False},
        "timestamp": "No data yet"
    }

state = load_state()

# --- CỘT TRÁI: THÔNG SỐ REAL-TIME & DỰ BÁO ---
col1, col2 = st.columns([1.2, 1])

with col1:
    st.subheader(f"📊 Sensor Metrics & AI Forecast (Last updated: {state['timestamp']})")
    m1, m2, m3 = st.columns(3)
    m1.metric("Current Temperature", f"{state['temperature']} °C", f"1h Forecast: {state['temp_predicted']} °C")
    m2.metric("Relative Humidity", f"{state['humidity']} %")
    m3.metric("Vapor Pressure Deficit (VPD)", f"{state['vpd']} kPa", f"Forecast: {state['vpd_predicted']} kPa")

    st.divider()
    st.subheader("🎛️ Actuator States")
    fan_on = state["relays"].get("fan", False)
    mist_on = state["relays"].get("mist", False)

    c_fan, c_mist = st.columns(2)
    c_fan.info(f"🌀 Canopy Circulation Fan: **{'ON' if fan_on else 'OFF'}**")
    c_mist.info(f"💦 Pre-cooling Misting Pump: **{'ON' if mist_on else 'OFF'}**")

    if st.button("🔄 Refresh Data"):
        st.rerun()

# --- CỘT PHẢI: TRỢ LÝ ẢO NÔNG HỌC GEMINI (N01) ---
with col2:
    st.subheader("🤖 Agronomist AI Copilot")

    if "messages" not in st.session_state:
        st.session_state.messages = [
            {
                "role": "assistant",
                "content": "Hello! I am your AI Agronomist Copilot. Would you like an analysis of the current VPD index or greenhouse microclimate status?"
            }
        ]

    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    if prompt := st.chat_input("Ask AI (e.g., Why did the circulation fan turn on automatically?)"):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        # Context Injection: Chèn thông số nhà kính thật vào prompt cho Gemini
        system_context = (
            f"You are an AI Agronomist Expert for a Smart Greenhouse Microclimate Monitoring Station.\n"
            f"Current real-time telemetry:\n"
            f"- Temperature: {state['temperature']}°C (1-hour AI forecast: {state['temp_predicted']}°C)\n"
            f"- Relative Humidity: {state['humidity']}%\n"
            f"- Current VPD: {state['vpd']} kPa (Forecasted VPD: {state['vpd_predicted']} kPa)\n"
            f"- Actuator states: Circulation Fan = {'ON' if fan_on else 'OFF'}, Misting Pump = {'ON' if mist_on else 'OFF'}.\n"
            f"Provide a concise, clear response in English explaining plant physiological mechanisms (stomatal conductance, transpiration, fungal risk) and actionable cultivation advice."
        )

        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            reply = "⚠️ `GEMINI_API_KEY` is not configured in the `.env` file."
        else:
            try:
                client = genai.Client(api_key=api_key)
                response = client.models.generate_content(
                    model="gemini-2.5-flash",
                    contents=f"{system_context}\n\nUser question: {prompt}"
                )
                reply = response.text
            except Exception as e:
                reply = f"Error calling Gemini API: {e}"

        st.session_state.messages.append({"role": "assistant", "content": reply})
        with st.chat_message("assistant"):
            st.markdown(reply)