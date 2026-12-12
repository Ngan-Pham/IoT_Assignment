# TinyML - Kiểm định Tín hiệu & Cảm biến ảo Bức xạ nắng (T04 & T05)

## 1. Kiến trúc 4 tầng nối tiếp (Không trùng lặp vai trò)
1. **Tầng 1 — Edge TinyML trên Yolo:UNO ESP32-S3 (`src/tinyml_task.cpp`, `include/tinyml_model.h`):**
   - **Signal Gatekeeper:** Phân loại trạng thái tín hiệu DHT20 (`Stable`, `Rapid_Heat_Surge`, `Rapid_Humid_Spike`, `Sensor_Fault_Noise`) — chặn mẫu lỗi ngay tại biên.
   - **Virtual Light Sensor (Cảm biến ảo bức xạ nắng):** Mạng **MLP `5 -> 32 (ReLU) -> 16 (ReLU) -> 4 (Softmax)`** suy luận 4 mức ánh sáng/bức xạ thực tế (`Night_Dark`, `Cloudy_LowLight`, `Moderate_Sun`, `Intense_Sun`) hoàn toàn từ DHT20 (`temperature`, `humidity`, `vpd`, `dT`, `dH`) mà không cần cảm biến lux vật lý.
2. **Tầng 2 — Gateway AI trên PC (`Gateway_Cloud_AI/ai_forecast.py`, `gateway.py`):**
   - Bỏ qua mẫu `Sensor_Fault_Noise` từ TinyML.
   - Dự báo **Nhiệt độ, Độ ẩm, VPD và Trạng thái ánh sáng sau 1 giờ** bằng `LinearRegression` trên cửa sổ trượt 15 mẫu.
3. **Tầng 3 — CoreIOT Cloud RuleChain (T11, T12, T13):**
   - Phân loại **nguy cơ cây trồng (`crop_risk`)**, tự động gửi RPC `setRelay` bật/tắt quạt & phun sương đón đầu, bắn cảnh báo Telegram.
4. **Tầng 4 — Trợ lý ảo Nông học LLM Gemini (`Gateway_Cloud_AI/app_streamlit.py`, N01):**
   - Đọc đầy đủ dữ liệu thực, tín hiệu cảm biến, bức xạ nắng ảo (+1h), dự báo vi khí hậu (+1h), nguy cơ cây trồng và trạng thái Relay để tư vấn người dùng.

## 2. Nguồn dữ liệu & Kết quả huấn luyện (`train_tinyml.py`)
- **Nguồn dữ liệu thật:** `raw_greenhouse_sensor_10min.csv` ([`Pandey-Shishir/greenhouse-rl-controller`](https://github.com/Pandey-Shishir/greenhouse-rl-controller/blob/main/data/greenhouse_sensor_10min.csv)), dùng trực tiếp nhãn đo thật **`indoor_light_lux`** (**16.322 mẫu** sạch sau lọc nhiễu; lưu bản cân bằng 2.000 mẫu tại `TinyML/dataset.csv`).
- **Kết quả đánh giá trên tập Test thực tế (3.265 mẫu, không chạm vào phân bố test):**
  - **Test Accuracy:** **70.57%** | **Macro F1:** **0.6739** | **Weighted F1:** **0.7129** (chi tiết trong `TinyML/training_metrics.json`).
- **Huấn luyện lại & xuất C++:**
  ```powershell
  python .\TinyML\train_tinyml.py
  ```
