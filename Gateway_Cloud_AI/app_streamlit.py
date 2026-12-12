import os
import json
import html as html_lib
import threading
import time
import uuid
from datetime import datetime

import altair as alt
import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

st.set_page_config(page_title="Greenhouse Gateway", layout="wide")

STATE_FILE = "latest_state.json"
HISTORY_FILE = "history.csv"
EVENTS_FILE = "events.jsonl"
COMMAND_DIR = "commands"
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")  # override in .env if Google renames it again
REFRESH_SECONDS = 5
# Lower thinking = faster first word. Options for Gemini 3: minimal, low, high. Set "" to use the model default.
THINKING_LEVEL = os.getenv("GEMINI_THINKING_LEVEL", "")
CHAT_TIMEOUT_S = 60  # give up on a Gemini call after this many seconds

# VPD bands (kPa) used for the scale and the status text
VPD_MAX = 2.5
VPD_BANDS = [
    (0.0, 0.4, "#B9C9D3", "Too low"),
    (0.4, 0.8, "#CFDFC9", "Low"),
    (0.8, 1.2, "#7FB096", "Optimal"),
    (1.2, 1.5, "#E8D192", "High"),
    (1.5, VPD_MAX, "#DB9A8C", "Stress"),
]

# ----------------------------------------------------------------------------
# Styling
# ----------------------------------------------------------------------------
st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600&display=swap');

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

.stApp, .stApp p, .stApp li, .stApp label, .stApp button,
.stApp input, .stApp textarea, .stApp h1, .stApp h2, .stApp h3 {
  font-family: 'IBM Plex Sans', system-ui, -apple-system, 'Segoe UI', sans-serif;
}
.stApp { background: var(--bg); color: var(--ink); }

header[data-testid="stHeader"], #MainMenu, footer { visibility: hidden; height: 0; }
.block-container { max-width: 1240px; padding: 2rem 2rem 3rem; }

/* page header */
.gh-title { font-size: 2.5rem; font-weight: 600; letter-spacing: -0.01em; margin: 0; }
.gh-sub { color: var(--muted); font-size: 1.02rem; margin-top: 4px; }
.gh-fresh { text-align: right; font-size: 0.85rem; color: var(--muted); padding-top: 6px; }
.gh-fresh b { color: var(--ink); font-weight: 500; }

/* section label */
.gh-h { font-size: 1.3rem; font-weight: 600; margin: 28px 0 10px; color: var(--ink); }
.chat-title { font-size: 1.75rem; font-weight: 600; letter-spacing: -0.01em; color: var(--ink); margin: 0;
  padding-bottom: 10px; border-bottom: 2px solid var(--accent); display: inline-block; }
.chat-sub { color: var(--muted); font-size: 0.92rem; line-height: 1.55; margin: 12px 0 14px; }
.sug-label { color: var(--muted); font-size: 0.86rem; margin: 4px 0 8px; }

/* panels */
.panel { background: var(--panel); border: 1px solid var(--line); border-radius: 6px; }

/* status banner */
.status { display: flex; gap: 14px; align-items: flex-start; padding: 14px 18px;
  border-left: 4px solid var(--ok); }
.status.watch { border-left-color: var(--warn); }
.status.alert { border-left-color: var(--bad); }
.status .s-head { font-weight: 600; font-size: 1.02rem; }
.status .s-body { color: var(--muted); font-size: 0.92rem; margin-top: 2px; }

/* readings */
.readings { display: grid; grid-template-columns: repeat(3, 1fr); }
.reading { padding: 16px 20px 18px; }
.reading + .reading { border-left: 1px solid var(--line); }
.r-label { color: var(--muted); font-size: 0.88rem; }
.r-value { font-size: 2.3rem; font-weight: 500; letter-spacing: -0.02em;
  font-variant-numeric: tabular-nums; line-height: 1.15; margin-top: 4px; }
.r-value span { font-size: 1rem; font-weight: 400; color: var(--muted); margin-left: 5px; }
.r-fc { margin-top: 6px; font-size: 0.88rem; color: var(--muted); font-variant-numeric: tabular-nums; }
.r-fc b { color: var(--ink); font-weight: 500; }

/* VPD scale */
.vpd { padding: 18px 20px 16px; }
.vpd-track { position: relative; margin: 26px 0; height: 28px; display: flex;
  border-radius: 3px; overflow: visible; }
.vpd-band { height: 100%; display: flex; align-items: center; justify-content: center;
  font-size: 0.74rem; color: #25332D; white-space: nowrap; overflow: hidden; }
.vpd-band:first-child { border-radius: 3px 0 0 3px; }
.vpd-band:last-child { border-radius: 0 3px 3px 0; }
.mk { position: absolute; top: -6px; bottom: -6px; width: 0; border-left: 2px solid var(--ink); }
.mk.fc { border-left-style: dashed; }
.mk span { position: absolute; left: 0; transform: translateX(-50%); white-space: nowrap;
  font-size: 0.78rem; font-variant-numeric: tabular-nums; color: var(--ink); }
.mk.now span { top: -20px; font-weight: 600; }
.mk.fc span { bottom: -20px; }
.vpd-scale { display: flex; justify-content: space-between; color: var(--muted);
  font-size: 0.76rem; font-variant-numeric: tabular-nums; margin-top: -10px; }

/* actuators */
.act { display: flex; justify-content: space-between; align-items: center; padding: 13px 20px; }
.act + .act { border-top: 1px solid var(--line); }
.act .a-name { font-weight: 500; }
.act .a-desc { color: var(--muted); font-size: 0.85rem; }
.pill { display: inline-flex; align-items: center; gap: 7px; font-size: 0.88rem; font-weight: 500; }
.dot { width: 9px; height: 9px; border-radius: 50%; background: var(--off); }
.pill.on .dot { background: var(--ok); box-shadow: 0 0 0 3px rgba(47,125,91,.18); }
.pill.on { color: var(--ok); }
.pill.off { color: var(--muted); }

/* divider between dashboard and assistant */
.chat-marker { display: none; }
[data-testid="stColumn"]:has(.chat-marker), [data-testid="column"]:has(.chat-marker) {
  border-left: 1px solid var(--line); padding-left: 2.2rem; }

/* chat: force readable colours */
.stApp { color-scheme: light; }
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] * { color: var(--muted); }
[data-testid="stToggle"] *, [data-testid="stCheckbox"] *, label[data-baseweb="checkbox"] *,
[data-testid="stWidgetLabel"] * { color: var(--ink) !important; font-size: 0.92rem; }
[data-testid="stChatInput"] { background: var(--panel); }
[data-testid="stChatInput"] textarea { color: var(--ink); }
/* chat */
.stButton > button { border: 1px solid var(--line); background: var(--panel); color: var(--ink);
  border-radius: 6px; font-size: 0.84rem; padding: 0.35rem 0.8rem; min-height: 0; }
.stButton > button div, .stButton > button p { justify-content: flex-start; text-align: left; width: 100%; margin: 0; }
.stButton { margin-bottom: -0.3rem; }
.st-key-refresh_now { margin: 0 !important; }
.st-key-refresh_now button { height: 2.5rem; min-height: 2.5rem; padding: 0 0.8rem;
  display: flex; align-items: center; justify-content: center; }
.st-key-refresh_now button div, .st-key-refresh_now button p {
  justify-content: center; text-align: center; line-height: 1; margin: 0; width: auto; }
[data-testid="stToggle"] { margin: 0; min-height: 2.5rem; display: flex; align-items: center; }
.gh-fresh { line-height: 1.4; }
.stButton > button:hover { border-color: var(--accent); color: var(--accent); background: var(--panel); }
.stButton > button:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
[data-testid="stToggle"] label p { font-size: 0.86rem; color: var(--muted); }

/* chat log */
.stApp [data-testid="stMarkdownContainer"] p { font-size: 0.97rem; line-height: 1.7; margin: 0 0 0.7rem; }
.stApp [data-testid="stMarkdownContainer"] li { font-size: 0.97rem; line-height: 1.7; }
.msg-user { background: #E9EFEC; border-radius: 6px; padding: 10px 14px; margin: 6px 0 14px;
  font-size: 0.97rem; line-height: 1.6; color: var(--ink); }

/* button labels: the global paragraph margin must not push the text upwards */
.stApp .stButton button [data-testid="stMarkdownContainer"] p { margin: 0 !important; line-height: 1.2; }

/* connection status, notes, charts, controls, event log */
.thinking { color: var(--muted); font-size: 0.95rem; padding: 4px 0; }
.conn { display: inline-flex; align-items: center; gap: 6px; font-size: 0.84rem; margin-right: 14px; }
.conn.up { color: var(--ok); } .conn.down { color: var(--bad); }
.conn.up .dot { background: var(--ok); } .conn.down .dot { background: var(--bad); }
.conn-src { color: var(--muted); font-size: 0.84rem; }
.gh-note { color: var(--muted); font-size: 0.88rem; margin: -4px 0 10px; line-height: 1.5; }
.chart-title { font-size: 0.95rem; font-weight: 500; margin: 2px 0 0; }
.act-info { padding: 4px 0; }
.act-info .a-name { font-weight: 500; }
.act-info .a-desc { color: var(--muted); font-size: 0.85rem; }
.hr { border-top: 1px solid var(--line); margin: 6px 0; }
[class*="st-key-ctl_"] { margin: 0 !important; }
[class*="st-key-ctl_"] button { height: 2.4rem; min-height: 2.4rem; padding: 0 0.8rem;
  display: flex; align-items: center; justify-content: center; }
[class*="st-key-ctl_"] button div, [class*="st-key-ctl_"] button p {
  justify-content: center; text-align: center; line-height: 1; margin: 0; width: auto; }
.ev { display: grid; grid-template-columns: 72px 78px 1fr; gap: 10px; padding: 10px 18px;
  font-size: 0.9rem; align-items: baseline; line-height: 1.45; }
.ev + .ev { border-top: 1px solid var(--line); }
.ev-t { color: var(--muted); font-variant-numeric: tabular-nums; }
.ev-k { color: var(--muted); }
.ev-empty { padding: 18px; color: var(--muted); font-size: 0.92rem; line-height: 1.55; }

@media (max-width: 900px) {
  .readings { grid-template-columns: 1fr; }
  .reading + .reading { border-left: none; border-top: 1px solid var(--line); }
}
</style>
""",
    unsafe_allow_html=True,
)


def html(s: str) -> str:
    """Collapse indentation so Markdown never treats the HTML as a code block."""
    return " ".join(line.strip() for line in s.strip().splitlines())


# ----------------------------------------------------------------------------
# Data
# ----------------------------------------------------------------------------
def load_state():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {
        "temperature": 29.0,
        "humidity": 65.0,
        "temp_predicted": 30.2,
        "hum_predicted": 63.5,
        "vpd": 1.40,
        "vpd_predicted": 1.52,
        "relays": {"fan": False, "mist": False},
        "timestamp": "No data yet",
    }


def data_age_seconds(ts: str):
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%d/%m/%Y %H:%M:%S", "%H:%M:%S"):
        try:
            t = datetime.strptime(ts, fmt)
            if fmt == "%H:%M:%S":
                now = datetime.now()
                t = now.replace(hour=t.hour, minute=t.minute, second=t.second, microsecond=0)
            return max(0, (datetime.now() - t).total_seconds())
        except (ValueError, TypeError):
            continue
    return None


def assess(s):
    t, h = s["temperature"], s["humidity"]
    v, vp, tp = s["vpd"], s["vpd_predicted"], s["temp_predicted"]
    if t > 33 or v > 1.5:
        return "alert", "Heat stress risk", (
            f"Temperature is {t} °C and VPD is {v} kPa. Leaves lose water faster than roots "
            f"can supply it, so stomata tend to close and photosynthesis slows."
        )
    if h > 88:
        return "alert", "Fungal risk", (
            f"Humidity is {h}%. Prolonged air this humid lets water condense on leaves, "
            f"which favours botrytis and powdery mildew."
        )
    if vp > 1.5 or tp > 33:
        return "watch", "Pre-cooling expected", (
            f"Forecast VPD reaches {vp} kPa within the hour. The fan and misting pump "
            f"may start ahead of the peak."
        )
    if v < 0.4:
        return "watch", "Air too humid for transpiration", (
            f"VPD is {v} kPa. Plants transpire little at this level, which slows nutrient uptake."
        )
    if v < 0.8:
        return "watch", "VPD slightly low", (
            f"VPD is {v} kPa, below the optimal 0.8 to 1.2 kPa. Transpiration is a bit slow."
        )
    if v <= 1.2:
        return "ok", "Within target range", (
            f"VPD is {v} kPa and the one-hour forecast is {vp} kPa."
        )
    return "watch", "VPD slightly high", (
        f"VPD is {v} kPa, above the optimal 0.8 to 1.2 kPa. Forecast in one hour: {vp} kPa."
    )


def load_history(n=90):
    if not os.path.exists(HISTORY_FILE):
        return None
    try:
        df = pd.read_csv(HISTORY_FILE, parse_dates=["time"]).tail(n)
    except Exception:
        return None
    return df if len(df) >= 2 else None


def load_events(n=10):
    """Newest first."""
    if not os.path.exists(EVENTS_FILE):
        return []
    try:
        with open(EVENTS_FILE, "r", encoding="utf-8") as f:
            lines = f.readlines()[-n:]
    except OSError:
        return []
    out = []
    for ln in lines:
        try:
            out.append(json.loads(ln))
        except ValueError:
            continue
    return out[::-1]


def send_command(device: str, state: bool):
    """Drop a command file for gateway.py to pick up (written atomically)."""
    os.makedirs(COMMAND_DIR, exist_ok=True)
    name = f"{time.time_ns()}_{device}"
    tmp = os.path.join(COMMAND_DIR, name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"device": device, "state": bool(state)}, f)
    os.replace(tmp, os.path.join(COMMAND_DIR, name + ".json"))


INK, ACCENT, MUTED, LINE = "#16231D", "#1F5C4A", "#62706A", "#DCE2DF"


def trend_chart(df, measured, forecast, unit, band=None):
    order = ["Measured", "Forecast (+1 h)"]
    d = (df[["time", measured, forecast]]
         .rename(columns={measured: order[0], forecast: order[1]})
         .melt("time", var_name="series", value_name="value"))
    lines = alt.Chart(d).mark_line(strokeWidth=2).encode(
        x=alt.X("time:T", axis=alt.Axis(title=None, format="%H:%M:%S", tickCount=3, grid=False,
                                        labelColor=MUTED, domainColor=LINE, tickColor=LINE)),
        y=alt.Y("value:Q", scale=alt.Scale(zero=False),
                axis=alt.Axis(title=unit, labelColor=MUTED, titleColor=MUTED,
                              gridColor="#EDF0EE", domain=False, ticks=False)),
        color=alt.Color("series:N", scale=alt.Scale(domain=order, range=[INK, ACCENT]),
                        legend=alt.Legend(orient="top", title=None, labelColor=INK, symbolType="stroke")),
        strokeDash=alt.StrokeDash("series:N", scale=alt.Scale(domain=order, range=[[1, 0], [5, 4]]),
                                  legend=None),
    )
    layers = [lines]
    if band:
        b = pd.DataFrame({"lo": [band[0]], "hi": [band[1]]})
        layers.insert(0, alt.Chart(b).mark_rect(color="#7FB096", opacity=0.25).encode(y="lo:Q", y2="hi:Q"))
    return (alt.layer(*layers).properties(height=190)
            .configure_view(strokeWidth=0).configure(background="#FFFFFF"))


# ----------------------------------------------------------------------------
# Header
# ----------------------------------------------------------------------------
st.markdown(
    '<div class="gh-title">Greenhouse Gateway</div>'
    '<div class="gh-sub">Live readings, one-hour forecast and agronomist assistant</div>',
    unsafe_allow_html=True,
)

left, right = st.columns([1.35, 1], gap="large")


# ----------------------------------------------------------------------------
# Left column: live dashboard (re-runs on its own, chat is untouched)
# ----------------------------------------------------------------------------
def render_dashboard():
    bar_info, bar_toggle, bar_btn = st.columns([2.2, 1.5, 1], vertical_alignment="center")
    with bar_toggle:
        auto = st.toggle(f"Auto-refresh ({REFRESH_SECONDS} s)", value=True, key="auto_refresh")
    with bar_btn:
        manual = st.button("Refresh now", key="refresh_now", use_container_width=True)

    # reload from file when auto-refresh is on, when asked, after a control click, or on first run
    force = st.session_state.pop("force_reload", False)
    if auto or manual or force or "last_state" not in st.session_state:
        st.session_state.last_state = load_state()
    s = st.session_state.last_state
    relays = s.get("relays", {})
    fan_on = bool(relays.get("fan", False))
    vent_on = bool(relays.get("vent", False))
    shade_on = bool(relays.get("shade", False))
    mist_on = bool(relays.get("mist", False))

    age = data_age_seconds(str(s["timestamp"]))
    stale = age is not None and age > 60
    if stale:
        fresh = (f'<span style="color:var(--bad)">No new data for {int(age // 60)} min</span>'
                 f' &nbsp; Last update <b>{s["timestamp"]}</b>')
    else:
        fresh = f'Last update <b>{s["timestamp"]}</b>'
    conn = ""
    gw = s.get("status")
    if gw and not stale:
        up = gw.get("coreiot")
        conn = (f'<div style="margin-top:4px"><span class="conn {"up" if up else "down"}"><span class="dot"></span>'
                f'CoreIOT {"connected" if up else "offline"}</span>'
                f'<span class="conn-src">Input: {html_lib.escape(str(gw.get("input", "unknown")))}</span></div>')
    with bar_info:
        st.markdown(f'<div class="gh-fresh" style="text-align:left;padding:0">{fresh}{conn}</div>',
                    unsafe_allow_html=True)

    # status
    level, head, body = assess(s)
    cls = "" if level == "ok" else level
    st.markdown(
        html(f'<div class="panel status {cls}"><div><div class="s-head">{head}</div>'
             f'<div class="s-body">{body}</div></div></div>'),
        unsafe_allow_html=True,
    )

    # readings
    d_t = s["temp_predicted"] - s["temperature"]
    hum_pred = s.get("hum_predicted", s["humidity"])
    d_h = hum_pred - s["humidity"]
    d_v = s["vpd_predicted"] - s["vpd"]
    st.markdown('<div class="gh-h">Readings</div>', unsafe_allow_html=True)
    st.markdown(
        html(f"""
        <div class="panel readings">
          <div class="reading">
            <div class="r-label">Temperature</div>
            <div class="r-value">{s['temperature']}<span>°C</span></div>
            <div class="r-fc">In 1 hour <b>{s['temp_predicted']} °C</b> ({d_t:+.1f})</div>
          </div>
          <div class="reading">
            <div class="r-label">Relative humidity</div>
            <div class="r-value">{s['humidity']}<span>%</span></div>
            <div class="r-fc">In 1 hour <b>{hum_pred} %</b> ({d_h:+.1f})</div>
          </div>
          <div class="reading">
            <div class="r-label">Vapor pressure deficit</div>
            <div class="r-value">{s['vpd']}<span>kPa</span></div>
            <div class="r-fc">In 1 hour <b>{s['vpd_predicted']} kPa</b> ({d_v:+.2f})</div>
          </div>
        </div>
        """),
        unsafe_allow_html=True,
    )

    # Edge TinyML (Signal Gatekeeper + Virtual Light Sensor) & RuleChain Crop Risk
    sig_st = str(s.get("signal_status", "Stable"))
    light_now = str(s.get("light_state", "Moderate_Sun"))
    light_conf = float(s.get("light_conf", 0.0)) * 100.0
    light_pred = str(s.get("light_predicted", light_now))
    crop_risk = str(s.get("crop_risk", "Optimal"))

    sig_color = "var(--ok)" if sig_st == "Stable" else ("var(--bad)" if "Fault" in sig_st else "var(--warn)")
    risk_color = "var(--ok)" if crop_risk == "Optimal" else ("var(--warn)" if "Mild" in crop_risk else "var(--bad)")

    st.markdown('<div class="gh-h">Edge TinyML &amp; crop risk pipeline</div>', unsafe_allow_html=True)
    st.markdown(
        html(f"""
        <div class="panel readings">
          <div class="reading">
            <div class="r-label">Signal gatekeeper (ESP32-S3)</div>
            <div class="r-value" style="font-size:1.3rem;margin-top:8px;color:{sig_color}">{html_lib.escape(sig_st.replace('_', ' '))}</div>
            <div class="r-fc">Filters corrupted spikes before Gateway +1 h AI</div>
          </div>
          <div class="reading">
            <div class="r-label">Predict light sensor (TinyML)</div>
            <div class="r-value" style="font-size:1.3rem;margin-top:8px">{html_lib.escape(light_now.replace('_', ' '))}</div>
            <div class="r-fc">Conf <b>{light_conf:.0f}%</b> &middot; In 1 hour <b>{html_lib.escape(light_pred.replace('_', ' '))}</b></div>
          </div>
          <div class="reading">
            <div class="r-label">Crop risk (RuleChain)</div>
            <div class="r-value" style="font-size:1.3rem;margin-top:8px;color:{risk_color}">{html_lib.escape(crop_risk.replace('_', ' '))}</div>
            <div class="r-fc">Drives proactive fan &amp; misting relay control</div>
          </div>
        </div>
        """),
        unsafe_allow_html=True,
    )

    # VPD scale
    def pos(v):
        return max(0.0, min(v / VPD_MAX, 1.0)) * 100

    bands = "".join(
        f'<div class="vpd-band" style="width:{(b - a) / VPD_MAX * 100:.2f}%;background:{c}">{name}</div>'
        for a, b, c, name in VPD_BANDS
    )
    st.markdown('<div class="gh-h">VPD against target range</div>', unsafe_allow_html=True)
    st.markdown(
        html(f"""
        <div class="panel vpd">
          <div class="vpd-track">
            {bands}
            <div class="mk now" style="left:{pos(s['vpd']):.2f}%"><span>Now {s['vpd']}</span></div>
            <div class="mk fc" style="left:{pos(s['vpd_predicted']):.2f}%"><span>+1 h {s['vpd_predicted']}</span></div>
          </div>
          <div class="vpd-scale"><span>0</span><span>0.5</span><span>1.0</span><span>1.5</span><span>2.0</span><span>2.5 kPa</span></div>
        </div>
        """),
        unsafe_allow_html=True,
    )

    # trend
    st.markdown('<div class="gh-h">Trend</div>', unsafe_allow_html=True)
    st.markdown('<div class="gh-note">Recent readings. The forecast line shows what the model predicted '
                'for one hour after each reading.</div>', unsafe_allow_html=True)
    hist = load_history()
    with st.container(border=True):
        if hist is None:
            st.markdown('<div class="ev-empty">Not enough history yet. Charts appear after the gateway '
                        'has recorded a few readings.</div>', unsafe_allow_html=True)
        else:
            c1, c2 = st.columns(2)
            with c1:
                st.markdown('<div class="chart-title">Temperature (°C)</div>', unsafe_allow_html=True)
                st.altair_chart(trend_chart(hist, "temperature", "temp_predicted", "°C"),
                                use_container_width=True, theme=None)
            with c2:
                st.markdown('<div class="chart-title">VPD (kPa), shaded = optimal 0.8 to 1.2</div>',
                            unsafe_allow_html=True)
                st.altair_chart(trend_chart(hist, "vpd", "vpd_predicted", "kPa", band=(0.8, 1.2)),
                                use_container_width=True, theme=None)

    # actuators with manual control
    def act_row(key, name, desc, on):
        c_info, c_state, c_btn = st.columns([2.3, 1, 1.2], vertical_alignment="center")
        with c_info:
            st.markdown(f'<div class="act-info"><div class="a-name">{name}</div>'
                        f'<div class="a-desc">{desc}</div></div>', unsafe_allow_html=True)
        with c_state:
            cls_ = "on" if on else "off"
            st.markdown(f'<div class="pill {cls_}"><span class="dot"></span>{"On" if on else "Off"}</div>',
                        unsafe_allow_html=True)
        with c_btn:
            if st.button("Turn off" if on else "Turn on", key=f"ctl_{key}", use_container_width=True):
                send_command(key, not on)
                st.session_state.force_reload = True
                st.toast(f"{name}: command sent to the gateway")
                time.sleep(0.9)  # give gateway.py a moment to apply it
                if hasattr(st, "fragment"):
                    st.rerun(scope="fragment")
                else:
                    st.rerun()

    st.markdown('<div class="gh-h">Actuators</div>', unsafe_allow_html=True)
    st.markdown('<div class="gh-note">Manual switches go through the gateway to the 4-channel relay board. '
                'CoreIOT rules can change the state again afterwards.</div>', unsafe_allow_html=True)
    with st.container(border=True):
        act_row("fan", "Circulation fan (Relay 1)", "Moves air across the canopy", fan_on)
        st.markdown('<div class="hr"></div>', unsafe_allow_html=True)
        act_row("vent", "Exhaust / Vent fan (Relay 2)", "Removes excess heat and humidity", vent_on)
        st.markdown('<div class="hr"></div>', unsafe_allow_html=True)
        act_row("shade", "Sun shade screen (Relay 3)", "Blocks intense solar radiation", shade_on)
        st.markdown('<div class="hr"></div>', unsafe_allow_html=True)
        act_row("mist", "Misting pump (Relay 4)", "Pre-cooling before a heat peak", mist_on)
        st.markdown('<div class="hr"></div>', unsafe_allow_html=True)
        c_m_info, c_m_on, c_m_off = st.columns([2.3, 1.1, 1.1], vertical_alignment="center")
        with c_m_info:
            st.markdown('<div class="act-info"><div class="a-name">Master control (All 4 relays)</div>'
                        '<div class="a-desc">Turn all channels on or off simultaneously</div></div>',
                        unsafe_allow_html=True)
        with c_m_on:
            if st.button("Turn all on", key="ctl_all_on", use_container_width=True):
                send_command("all", True)
                st.session_state.force_reload = True
                st.toast("All 4 relays: ON command sent to the gateway")
                time.sleep(0.9)
                if hasattr(st, "fragment"):
                    st.rerun(scope="fragment")
                else:
                    st.rerun()
        with c_m_off:
            if st.button("Turn all off", key="ctl_all_off", use_container_width=True):
                send_command("all", False)
                st.session_state.force_reload = True
                st.toast("All 4 relays: OFF command sent to the gateway")
                time.sleep(0.9)
                if hasattr(st, "fragment"):
                    st.rerun(scope="fragment")
                else:
                    st.rerun()


with left:
    if hasattr(st, "fragment"):
        st.fragment(run_every=REFRESH_SECONDS)(render_dashboard)()
    else:
        render_dashboard()


# ----------------------------------------------------------------------------
# Right column: agronomist assistant
# ----------------------------------------------------------------------------
SUGGESTIONS = [
    "Is the current VPD good for the plants?",
    "Why might the fan start automatically?",
    "What should I adjust in the next hour?",
]

if "messages" not in st.session_state:
    st.session_state.messages = []


def build_context():
    s = load_state()
    relays = s.get("relays", {})
    fan = "ON" if relays.get("fan") else "OFF"
    vent = "ON" if relays.get("vent") else "OFF"
    shade = "ON" if relays.get("shade") else "OFF"
    mist = "ON" if relays.get("mist") else "OFF"
    sig_st = s.get("signal_status", "Stable")
    light_now = s.get("light_state", "Moderate_Sun")
    light_conf = float(s.get("light_conf", 0.0)) * 100.0
    light_pred = s.get("light_predicted", light_now)
    crop_risk = s.get("crop_risk", "Optimal")
    parts = [
        "You are an agronomist for a smart greenhouse microclimate station.",
        "Current telemetry, Edge TinyML inference, 1-hour Gateway forecast & RuleChain crop risk:",
        f"- Temperature: {s['temperature']} °C (1-hour Gateway forecast: {s['temp_predicted']} °C)",
        f"- Relative humidity: {s['humidity']} % (1-hour Gateway forecast: {s.get('hum_predicted', s['humidity'])} %)",
        f"- VPD: {s['vpd']} kPa (1-hour Gateway forecast: {s['vpd_predicted']} kPa)",
        f"- Edge TinyML Signal Status: {sig_st}",
        f"- Edge TinyML Virtual Light / Solar Radiation: {light_now} ({light_conf:.0f}% conf) -> 1-hour forecast: {light_pred}",
        f"- RuleChain Crop Risk Classification: {crop_risk}",
        f"- Relays: Circulation fan={fan}, Exhaust/Vent fan={vent}, Sun shade screen={shade}, Misting pump={mist}",
    ]
    events = load_events(8)[::-1]  # oldest first
    if events:
        parts.append("Recent events (oldest first):")
        parts += [f"- {e.get('ts', '')}: {e.get('message', '')}" for e in events]
    parts.append(
        "Rules for responding in English:\n"
        "1. If the user only sends a casual greeting (e.g., 'hello', 'hi'), reply warmly in 1–2 short sentences "
        "summarizing the current greenhouse status and ask how you can help—do NOT use bullet points.\n"
        "2. For technical or agronomic questions, answer in under 150 words using Markdown with literal double-asterisks for bolding:\n"
        "   - Start with a 1-sentence summary containing **bolded key status**.\n"
        "   - Use 2-3 concise bullet points (e.g., - **VPD & Transpiration:** ..., - **Stomatal Conductance:** ..., - **Recommended Action:** ...).\n"
        "   - Always bold exact sensor values (e.g., **2.253 kPa**, **58.8%**) and key terms. "
        "Reference recent events if asked why an actuator switched."
    )
    return "\n".join(parts)


@st.cache_resource
def job_store():
    """Answers are generated in a background thread, so the dashboard's timed
    refreshes cannot interrupt a request that is still running."""
    return {}


def gemini_stream(api_key: str, contents: str, system: str):
    client = genai.Client(api_key=api_key,
                          http_options=types.HttpOptions(timeout=CHAT_TIMEOUT_S * 1000))

    def make_config(with_thinking: bool):
        if with_thinking and THINKING_LEVEL:
            try:
                return types.GenerateContentConfig(
                    system_instruction=system,
                    thinking_config=types.ThinkingConfig(thinking_level=THINKING_LEVEL),
                )
            except Exception:
                pass  # older google-genai without thinking_level
        return types.GenerateContentConfig(system_instruction=system)

    for with_thinking in (True, False):  # retry once without the thinking setting
        started = False
        try:
            for chunk in client.models.generate_content_stream(
                model=MODEL, contents=contents, config=make_config(with_thinking)
            ):
                if chunk.text:
                    started = True
                    yield chunk.text
            return
        except Exception as e:
            # only retry when the thinking setting itself was rejected
            if started or not with_thinking or "thinking" not in str(e).lower():
                raise


def run_job(job, api_key, contents, system):
    try:
        for piece in gemini_stream(api_key, contents, system):
            job["text"] += piece
    except Exception as e:
        job["error"] = str(e)
    finally:
        job["done"] = True


def show_history():
    for m in st.session_state.messages:
        if m["role"] == "user":
            safe = html_lib.escape(m["content"]).replace("\n", "<br>")
            st.markdown(f'<div class="msg-user">{safe}</div>', unsafe_allow_html=True)
        else:
            st.markdown(m["content"])


def render_chat():
    show_history()
    pending_id = st.session_state.get("pending_job")
    if not pending_id:
        return
    job = job_store().get(pending_id)
    elapsed = time.time() - job["started"] if job else 0
    finished = job is None or job["done"] or elapsed > CHAT_TIMEOUT_S + 15

    if not finished:
        if job["text"]:
            st.markdown(job["text"])
        else:
            st.markdown(f'<div class="thinking">Analysing readings ({int(elapsed)} s)</div>',
                        unsafe_allow_html=True)
        if not hasattr(st, "fragment"):  # old Streamlit: no polling, so wait here
            while not job["done"] and time.time() - job["started"] <= CHAT_TIMEOUT_S + 15:
                time.sleep(0.3)
            st.rerun()
        return

    if job and job["done"] and job["text"]:
        reply = job["text"]
        if job["error"]:
            reply += f"\n\n_The answer was cut off: {job['error']}_"
    elif job and job["done"]:
        reply = f"The Gemini request failed: {job['error'] or 'empty response'}"
    else:
        reply = "Gemini did not respond in time. Please try again."
    st.session_state.messages.append({"role": "assistant", "content": reply})
    st.session_state.pending_job = None
    job_store().pop(pending_id, None)
    st.rerun()


with right:
    st.markdown('<div class="chat-marker"></div>', unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown('<div class="chat-title">Agronomist assistant</div>', unsafe_allow_html=True)
        st.markdown(
            '<div class="chat-sub">Ask about the current readings, the forecast, or why an actuator switched on. '
            'Answers use the latest sensor data.</div>',
            unsafe_allow_html=True,
        )

        busy = st.session_state.get("pending_job") is not None
        chat_box = st.container(height=470, border=False)
        typed = st.chat_input("Ask about the greenhouse", disabled=busy)
        prompt = typed

        with chat_box:
            sug_slot = st.empty()
            if not st.session_state.messages and not busy:
                with sug_slot.container():
                    st.markdown('<div class="sug-label">Suggested questions</div>', unsafe_allow_html=True)
                    for sug in SUGGESTIONS:
                        if st.button(sug, key=f"sug_{sug}", use_container_width=True):
                            prompt = sug

            if prompt and not busy:
                sug_slot.empty()  # hide the suggestions as soon as a question is sent
                api_key = os.getenv("GEMINI_API_KEY")
                st.session_state.messages.append({"role": "user", "content": prompt})
                if not api_key:
                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": "`GEMINI_API_KEY` is missing. Add it to the `.env` file and restart the app.",
                    })
                else:
                    recent = st.session_state.messages[-7:-1]  # earlier turns, without the new prompt
                    transcript = "\n".join(f"{m['role']}: {m['content']}" for m in recent)
                    contents = f"{transcript}\n\nuser: {prompt}" if transcript else prompt
                    job = {"text": "", "done": False, "error": None, "started": time.time()}
                    job_id = uuid.uuid4().hex
                    job_store()[job_id] = job
                    st.session_state.pending_job = job_id
                    threading.Thread(target=run_job, args=(job, api_key, contents, build_context()),
                                     daemon=True).start()

            polling = st.session_state.get("pending_job") is not None
            if hasattr(st, "fragment"):
                st.fragment(run_every=0.7 if polling else None)(render_chat)()
            else:
                render_chat()

    # ---- event log (own panel under the assistant)
    TYPE_LABEL = {
        "actuator": "Actuator",
        "vpd": "VPD",
        "forecast": "Forecast",
        "signal": "Signal",
        "light": "Light",
        "system": "System",
    }

    def render_events():
        events = load_events(10)
        st.markdown('<div class="gh-h">Event log</div>', unsafe_allow_html=True)
        if not events:
            body = ('<div class="ev-empty">No events yet. Events are recorded when an actuator changes state, '
                    'VPD moves to another zone, or the forecast crosses 1.5 kPa.</div>')
        else:
            body = "".join(
                f'<div class="ev"><span class="ev-t">{html_lib.escape(str(e.get("ts", ""))[-8:])}</span>'
                f'<span class="ev-k">{TYPE_LABEL.get(e.get("type"), "Event")}</span>'
                f'<span>{html_lib.escape(str(e.get("message", "")))}</span></div>'
                for e in events
            )
        st.markdown(f'<div class="panel">{body}</div>', unsafe_allow_html=True)

    if hasattr(st, "fragment"):
        st.fragment(run_every=REFRESH_SECONDS)(render_events)()
    else:
        render_events()