import math
import numpy as np
from sklearn.linear_model import LinearRegression

LIGHT_LEVELS = ["Night_Dark", "Cloudy_LowLight", "Moderate_Sun", "Intense_Sun"]
LIGHT_TO_IDX = {name: i for i, name in enumerate(LIGHT_LEVELS)}


class MicroclimateForecaster:
    def __init__(self, window_size=15):
        self.window_size = window_size
        self.temp_history = []
        self.hum_history = []
        self.light_history = []

    def calculate_vpd(self, temp_c: float, hum_pct: float) -> float:
        """Tính độ hụt áp suất hơi nước VPD (đơn vị: kPa)"""
        svp = 0.61078 * math.exp((17.27 * temp_c) / (temp_c + 237.3))
        vpd = svp * (1.0 - (hum_pct / 100.0))
        return round(vpd, 3)

    def _predict_linear(self, history: list, current_val: float, min_val: float, max_val: float) -> float:
        """Hàm dùng chung: dự báo giá trị sau 1 giờ dựa trên xu hướng trượt"""
        history.append(current_val)
        if len(history) > self.window_size:
            history.pop(0)

        if len(history) < 5:
            return round(current_val, 2)

        X = np.arange(len(history)).reshape(-1, 1)
        y = np.array(history)
        model = LinearRegression().fit(X, y)

        future_step = [[len(history) + 6]]
        pred = float(model.predict(future_step)[0])
        pred = max(min_val, min(max_val, pred))
        return round(pred, 2)

    def predict_next_hour(self, current_temp: float) -> float:
        """Dự báo nhiệt độ sau 1 giờ dựa trên xu hướng trượt"""
        return self._predict_linear(self.temp_history, current_temp, 15.0, 50.0)

    def predict_next_hour_humidity(self, current_hum: float) -> float:
        """Dự báo độ ẩm tương đối sau 1 giờ dựa trên xu hướng trượt"""
        return self._predict_linear(self.hum_history, current_hum, 20.0, 99.0)

    def predict_next_hour_light(self, current_light_state: str) -> str:
        """Dự báo trạng thái bức xạ / ánh sáng sau 1 giờ từ chuỗi cảm biến ảo TinyML"""
        idx = float(LIGHT_TO_IDX.get(current_light_state, 2))
        pred_idx = self._predict_linear(self.light_history, idx, 0.0, 3.0)
        return LIGHT_LEVELS[int(round(pred_idx))]

    @staticmethod
    def classify_crop_risk(temp_pred: float, hum_pred: float, vpd_pred: float, light_pred: str) -> str:
        """Phân loại nguy cơ cây trồng đồng bộ với RuleChain CoreIOT"""
        if temp_pred > 33.0 or (vpd_pred > 1.5 and light_pred == "Intense_Sun"):
            return "Severe_Heat_Stress"
        if hum_pred > 88.0 or vpd_pred < 0.4:
            return "High_Humidity_Fungus"
        if temp_pred < 15.0:
            return "Cold_Stress"
        if vpd_pred > 1.5:
            return "High_VPD_Stress"
        if vpd_pred < 0.8 or vpd_pred > 1.2:
            return "Mild_Stress"
        return "Optimal"
