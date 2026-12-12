"""
TinyML Pipeline: Dual-Function Edge AI on ESP32-S3 (Yolo:UNO)
1. Virtual Light / Solar Radiation Sensor (Trained MLP: 4 -> 24 -> 12 -> 4)
   - Uses 100% real indoor greenhouse sensor data with REAL measured ground-truth
     `indoor_light_lux` from Pandey-Shishir/greenhouse-rl-controller
     (data/greenhouse_sensor_10min.csv).
   - Input features (from DHT20 only): [temperature, humidity, dT, dH]
   - Output classes (4 solar/light states):
       0: Night_Dark       (lux <= 10)
       1: Cloudy_LowLight  (10 < lux <= 1000)
       2: Moderate_Sun     (1000 < lux <= 6000)
       3: Intense_Sun      (lux > 6000)
2. Signal Quality & Event Gatekeeper (On-device Signal State Classifier)
   - Classifies DHT20 signal into:
       Stable | Rapid_Heat_Surge | Rapid_Humid_Spike | Sensor_Fault_Noise
   - Protects Gateway T09 forecasting from corrupted sensor spikes.

Exports:
- TinyML/dataset.csv          (balanced 2,000-row real dataset for Edge Impulse / report)
- TinyML/training_metrics.json (full evaluation metrics + confusion matrix)
- include/tinyml_model.h      (zero-dependency C++ inference header for ESP32-S3)
"""

import os
import json
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.neural_network import MLPClassifier
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RAW_CSV = os.path.join(BASE_DIR, "raw_greenhouse_sensor_10min.csv")
PROCESSED_CSV = os.path.join(BASE_DIR, "dataset.csv")
METRICS_JSON = os.path.join(BASE_DIR, "training_metrics.json")
CPP_HEADER = os.path.abspath(os.path.join(BASE_DIR, "..", "include", "tinyml_model.h"))

LIGHT_CLASSES = [
    "Night_Dark",
    "Cloudy_LowLight",
    "Moderate_Sun",
    "Intense_Sun",
]
EDGE_IMPULSE_PER_CLASS = 500
RANDOM_STATE = 42


def assign_light_class(lux: float) -> int:
    if lux <= 10.0:
        return 0  # Night_Dark
    if lux <= 1000.0:
        return 1  # Cloudy_LowLight
    if lux <= 6000.0:
        return 2  # Moderate_Sun
    return 3      # Intense_Sun


def load_and_preprocess() -> pd.DataFrame:
    if not os.path.exists(RAW_CSV):
        raise FileNotFoundError(f"Raw dataset not found: {RAW_CSV}")

    raw = pd.read_csv(RAW_CSV)
    print(f"[Data] Loaded raw CSV: {len(raw)} rows")

    raw["timestamp"] = pd.to_datetime(raw["timestamp"])
    raw = raw.sort_values("timestamp").reset_index(drop=True)

    T = raw["indoor_temperature_c"]
    H = raw["indoor_humidity_pct"]
    L = raw["indoor_light_lux"]
    VPD = 0.61078 * np.exp((17.27 * T) / (T + 237.3)) * (1.0 - H / 100.0)

    df = pd.DataFrame({
        "timestamp": raw["timestamp"],
        "temperature": T,
        "humidity": H,
        "vpd": VPD,
        "dT": T.diff(1),
        "dH": H.diff(1),
        "light_lux": L,
        "dt_prev_s": (raw["timestamp"] - raw["timestamp"].shift(1)).dt.total_seconds(),
    })

    # Clean NaN, sensor spikes, and large timestamp gaps
    df = df.dropna().copy()
    df = df[
        df["temperature"].between(5.0, 55.0)
        & df["humidity"].between(10.0, 100.0)
        & df["dT"].between(-10.0, 10.0)
        & df["dH"].between(-30.0, 30.0)
        & (df["light_lux"] >= 0.0)
        & (df["dt_prev_s"] <= 1200)
    ].reset_index(drop=True)

    df["class_idx"] = df["light_lux"].map(assign_light_class)
    df["label"] = df["class_idx"].map(lambda i: LIGHT_CLASSES[i])

    counts = {c: int((df["label"] == c).sum()) for c in LIGHT_CLASSES}
    print(f"[Data] Cleaned real indoor samples with ground-truth lux: {len(df)}")
    print(f"[Data] Light class distribution: {counts}")

    # Save a balanced 2,000-row CSV (500/class) for Edge Impulse upload & inspection
    parts = []
    for c in LIGHT_CLASSES:
        part = df[df["label"] == c]
        n = min(EDGE_IMPULSE_PER_CLASS, len(part))
        parts.append(part.sample(n=n, random_state=RANDOM_STATE))
    export_df = pd.concat(parts, ignore_index=True)
    export_df = export_df[["temperature", "humidity", "dT", "dH", "label"]].copy()
    for col in ["temperature", "humidity", "dT", "dH"]:
        export_df[col] = export_df[col].round(2)
    export_df = export_df.sample(frac=1.0, random_state=RANDOM_STATE).reset_index(drop=True)
    export_df.to_csv(PROCESSED_CSV, index=False)
    print(f"[Data] Saved balanced 4-class Virtual Light dataset ({len(export_df)} rows) -> {PROCESSED_CSV}")

    return df


def export_cpp_header(
    scaler: StandardScaler,
    mlp: MLPClassifier,
    strat_acc: float,
    macro_f1: float,
    total_samples: int,
):
    w0, w1, w2 = mlp.coefs_
    b0, b1, b2 = mlp.intercepts_

    def fmt_1d(arr):
        return ", ".join(f"{float(v):.6f}f" for v in arr)

    def fmt_2d(mat):
        rows = []
        for r in mat:
            rows.append("    { " + ", ".join(f"{float(v):.6f}f" for v in r) + " }")
        return ",\n".join(rows)

    labels_cpp = ",\n".join(f'    "{c}"' for c in LIGHT_CLASSES)

    header = f"""#ifndef __TINYML_MODEL_H__
#define __TINYML_MODEL_H__

#include <Arduino.h>
#include <math.h>

// ============================================================================
// AUTO-GENERATED TINYML VIRTUAL LIGHT SENSOR + SIGNAL GATEKEEPER (ESP32-S3)
// 1. Virtual Light Sensor: MLP (5 -> 32 -> 16 -> 4, ReLU + Softmax)
//    Trained on REAL ground-truth indoor_light_lux from greenhouse_sensor_10min.csv
//    Samples: {total_samples} | Test Accuracy: {strat_acc * 100:.2f}% | Macro F1: {macro_f1:.4f}
//    Features: [temperature_c, humidity_pct, vpd_kpa, dT, dH]
// 2. Signal Gatekeeper: Stable | Rapid_Heat_Surge | Rapid_Humid_Spike | Sensor_Fault_Noise
// Generated by: TinyML/train_tinyml.py
// ============================================================================

static const int TINYML_LIGHT_NUM_CLASSES = 4;

static const char* TINYML_LIGHT_LABELS[4] = {{
{labels_cpp}
}};

// StandardScaler parameters (mean, scale) for [temperature, humidity, vpd, dT, dH]
static const float TINYML_MEAN[5]  = {{ {fmt_1d(scaler.mean_)} }};
static const float TINYML_SCALE[5] = {{ {fmt_1d(scaler.scale_)} }};

// Layer 1: 5 -> 32 (ReLU)
static const float TINYML_W0[5][32] = {{
{fmt_2d(w0)}
}};
static const float TINYML_B0[32] = {{ {fmt_1d(b0)} }};

// Layer 2: 32 -> 16 (ReLU)
static const float TINYML_W1[32][16] = {{
{fmt_2d(w1)}
}};
static const float TINYML_B1[16] = {{ {fmt_1d(b1)} }};

// Layer 3 (Output): 16 -> 4 (Softmax)
static const float TINYML_W2[16][4] = {{
{fmt_2d(w2)}
}};
static const float TINYML_B2[4] = {{ {fmt_1d(b2)} }};

// 1. Edge Signal Quality & Rapid-Event Gatekeeper
static inline void runTinyMLSignalClassifier(
    float tempC, float humPct, float dT, float dH,
    String &outSignalStatus, bool &outIsValid
) {{
    // Detect physically impossible readings or sudden sensor glitches
    if (isnan(tempC) || isnan(humPct) ||
        tempC < 0.0f || tempC > 60.0f ||
        humPct < 5.0f || humPct > 100.0f ||
        fabsf(dT) > 6.0f || fabsf(dH) > 25.0f) {{
        outSignalStatus = "Sensor_Fault_Noise";
        outIsValid = false;
        return;
    }}

    outIsValid = true;
    if (dT >= 0.8f) {{
        outSignalStatus = "Rapid_Heat_Surge";
    }} else if (dH >= 4.0f) {{
        outSignalStatus = "Rapid_Humid_Spike";
    }} else {{
        outSignalStatus = "Stable";
    }}
}}

// 2. Trained TinyML Virtual Light / Solar Radiation Sensor (MLP 5 -> 32 -> 16 -> 4)
static inline void runTinyMLLightSensor(
    float tempC, float humPct, float dT, float dH,
    String &outLightLabel, float &outConf
) {{
    float svp = 0.61078f * expf((17.27f * tempC) / (tempC + 237.3f));
    float vpd = svp * (1.0f - humPct / 100.0f);

    float x[5] = {{
        (tempC  - TINYML_MEAN[0]) / TINYML_SCALE[0],
        (humPct - TINYML_MEAN[1]) / TINYML_SCALE[1],
        (vpd    - TINYML_MEAN[2]) / TINYML_SCALE[2],
        (dT     - TINYML_MEAN[3]) / TINYML_SCALE[3],
        (dH     - TINYML_MEAN[4]) / TINYML_SCALE[4]
    }};

    float h1[32];
    for (int j = 0; j < 32; j++) {{
        float sum = TINYML_B0[j];
        for (int i = 0; i < 5; i++) {{
            sum += x[i] * TINYML_W0[i][j];
        }}
        h1[j] = sum > 0.0f ? sum : 0.0f;
    }}

    float h2[16];
    for (int j = 0; j < 16; j++) {{
        float sum = TINYML_B1[j];
        for (int i = 0; i < 32; i++) {{
            sum += h1[i] * TINYML_W1[i][j];
        }}
        h2[j] = sum > 0.0f ? sum : 0.0f;
    }}

    float logits[4];
    float maxLogit = -1e9f;
    for (int j = 0; j < 4; j++) {{
        float sum = TINYML_B2[j];
        for (int i = 0; i < 16; i++) {{
            sum += h2[i] * TINYML_W2[i][j];
        }}
        logits[j] = sum;
        if (sum > maxLogit) maxLogit = sum;
    }}

    float probs[4];
    float expSum = 0.0f;
    for (int j = 0; j < 4; j++) {{
        probs[j] = expf(logits[j] - maxLogit);
        expSum += probs[j];
    }}

    int bestIdx = 0;
    float bestProb = -1.0f;
    for (int j = 0; j < 4; j++) {{
        probs[j] /= expSum;
        if (probs[j] > bestProb) {{
            bestProb = probs[j];
            bestIdx = j;
        }}
    }}

    outLightLabel = String(TINYML_LIGHT_LABELS[bestIdx]);
    outConf = bestProb;
}}

#endif
"""
    with open(CPP_HEADER, "w", encoding="utf-8") as f:
        f.write(header)
    print(f"[Export] Saved C++ Virtual Light & Signal Gatekeeper header -> {CPP_HEADER}")


def main():
    df = load_and_preprocess()
    X = df[["temperature", "humidity", "vpd", "dT", "dH"]].values.astype(np.float32)
    y = df["class_idx"].values

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, stratify=y, random_state=RANDOM_STATE
    )

    # Balance training set across all 4 light classes (keep test set 100% untouched real distribution)
    rng = np.random.default_rng(RANDOM_STATE)
    max_cnt = max(int((y_train == c).sum()) for c in range(len(LIGHT_CLASSES)))
    bal_idx = []
    for c in range(len(LIGHT_CLASSES)):
        idx_c = np.where(y_train == c)[0]
        bal_idx.append(rng.choice(idx_c, size=max_cnt, replace=(len(idx_c) < max_cnt)))
    bal_idx = np.concatenate(bal_idx)
    rng.shuffle(bal_idx)
    X_train_bal, y_train_bal = X_train[bal_idx], y_train[bal_idx]

    scaler = StandardScaler()
    X_train_s = scaler.fit_transform(X_train_bal)
    X_test_s = scaler.transform(X_test)

    mlp = MLPClassifier(
        hidden_layer_sizes=(32, 16),
        activation="relu",
        solver="adam",
        alpha=1e-3,
        max_iter=500,
        early_stopping=True,
        n_iter_no_change=20,
        random_state=RANDOM_STATE,
    )
    mlp.fit(X_train_s, y_train_bal)

    y_pred = mlp.predict(X_test_s)
    acc = accuracy_score(y_test, y_pred)
    cm = confusion_matrix(y_test, y_pred, labels=list(range(len(LIGHT_CLASSES))))
    report_dict = classification_report(
        y_test, y_pred, labels=list(range(len(LIGHT_CLASSES))),
        target_names=LIGHT_CLASSES, output_dict=True
    )
    macro_f1 = float(report_dict["macro avg"]["f1-score"])

    print(f"\n[Train] Converged in {mlp.n_iter_} epochs | Test Accuracy: {acc * 100:.2f}% | Macro F1: {macro_f1:.4f}")
    print("\n[Eval] Classification Report (Real Ground-Truth indoor_light_lux):")
    print(classification_report(y_test, y_pred, labels=list(range(len(LIGHT_CLASSES))),
                                target_names=LIGHT_CLASSES, digits=4))
    print("[Eval] Confusion Matrix (rows=true, cols=pred):")
    print(cm)

    demo_cases = [
        (13.0, 62.0, -0.2,  0.3, "Night_Dark"),
        (18.5, 60.0,  0.1, -0.2, "Cloudy_LowLight"),
        (27.0, 52.0,  0.6, -1.2, "Moderate_Sun"),
        (36.5, 40.0,  1.2, -2.0, "Intense_Sun"),
    ]
    print("\n[Sanity Check] Virtual Light Sensor Scenarios:")
    for t, h, dt, dh, expected in demo_cases:
        v = 0.61078 * np.exp((17.27 * t) / (t + 237.3)) * (1.0 - h / 100.0)
        xs = scaler.transform([[t, h, v, dt, dh]])
        probs = mlp.predict_proba(xs)[0]
        idx = int(np.argmax(probs))
        print(
            f"  T={t:4.1f}C, H={h:4.1f}%, dT={dt:+4.1f}, dH={dh:+4.1f} -> "
            f"{LIGHT_CLASSES[idx]:16s} (conf={probs[idx]:.3f}) [expected: {expected}]"
        )

    export_cpp_header(scaler, mlp, acc, macro_f1, len(df))

    metrics = {
        "source": "Pandey-Shishir/greenhouse-rl-controller (data/greenhouse_sensor_10min.csv, real ground-truth indoor_light_lux)",
        "task": "Virtual Light / Solar Radiation Sensor (4 classes) + Signal Quality Gatekeeper",
        "features": ["temperature", "humidity", "vpd", "dT", "dH"],
        "light_classes": LIGHT_CLASSES,
        "signal_classes": ["Stable", "Rapid_Heat_Surge", "Rapid_Humid_Spike", "Sensor_Fault_Noise"],
        "total_samples": int(len(df)),
        "train_samples": int(len(X_train)),
        "test_samples": int(len(X_test)),
        "architecture": "MLP 5 -> 32 (ReLU) -> 16 (ReLU) -> 4 (Softmax)",
        "epochs": int(mlp.n_iter_),
        "test_accuracy": round(float(acc), 6),
        "macro_f1": round(macro_f1, 6),
        "per_class_f1": {c: round(float(report_dict[c]["f1-score"]), 4) for c in LIGHT_CLASSES},
        "confusion_matrix": cm.tolist(),
    }
    with open(METRICS_JSON, "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)
    print(f"[Metrics] Saved training metrics -> {METRICS_JSON}")


if __name__ == "__main__":
    main()
