import math
import numpy as np
from sklearn.linear_model import LinearRegression

class MicroclimateForecaster:
    def __init__(self, window_size=15):
        self.window_size = window_size
        self.temp_history = []

    def calculate_vpd(self, temp_c: float, hum_pct: float) -> float:
        """Tính độ hụt áp suất hơi nước VPD (đơn vị: kPa)"""
        svp = 0.61078 * math.exp((17.27 * temp_c) / (temp_c + 237.3))
        vpd = svp * (1.0 - (hum_pct / 100.0))
        return round(vpd, 3)

    def predict_next_hour(self, current_temp: float) -> float:
        """Dự báo nhiệt độ sau 1 giờ dựa trên xu hướng trượt"""
        self.temp_history.append(current_temp)
        if len(self.temp_history) > self.window_size:
            self.temp_history.pop(0)

        # Chưa đủ 5 mẫu thì trả về giá trị hiện tại
        if len(self.temp_history) < 5:
            return round(current_temp, 2)

        X = np.arange(len(self.temp_history)).reshape(-1, 1)
        y = np.array(self.temp_history)
        model = LinearRegression().fit(X, y)

        # Dự báo 6 bước tiếp theo trong tương lai (tương đương 1 giờ khi demo)
        future_step = [[len(self.temp_history) + 6]]
        t_pred = float(model.predict(future_step)[0])

        # Giới hạn biên độ hợp lý tránh nhiễu đột biến khi hơ máy sấy demo
        t_pred = max(15.0, min(50.0, t_pred))
        return round(t_pred, 2)