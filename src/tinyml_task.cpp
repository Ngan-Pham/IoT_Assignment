#include "tinyml_task.h"
#include "global.h"
#include "tinyml_model.h"
#include <math.h>

// Nếu đã export thêm thư viện Arduino từ Edge Impulse và giải nén vào lib/,
// hệ thống sẽ ưu tiên dùng run_classifier() của Edge Impulse cho Virtual Light Sensor.
// Ngược lại, hệ thống chạy:
//   1. Bộ kiểm định độ ổn định 5 mẫu (5-Sample Stability Gatekeeper & Value Selector)
//   2. Cảm biến ảo bức xạ nắng MLP (5 -> 32 -> 16 -> 4) huấn luyện trên indoor_light_lux
#if __has_include(<Greenhouse_Microclimate_inferencing.h>)
  #include <Greenhouse_Microclimate_inferencing.h>
  #define USE_EDGE_IMPULSE_MODEL 1
#else
  #define USE_EDGE_IMPULSE_MODEL 0
#endif

static const int TINYML_WIN_SIZE = 5; // Cửa sổ 5 mẫu đo liên tiếp

static float computeMedian(const float *arr, int n) {
    float tmp[TINYML_WIN_SIZE];
    for (int i = 0; i < n; i++) tmp[i] = arr[i];
    for (int i = 0; i < n - 1; i++) {
        for (int j = i + 1; j < n; j++) {
            if (tmp[j] < tmp[i]) {
                float sw = tmp[i];
                tmp[i] = tmp[j];
                tmp[j] = sw;
            }
        }
    }
    if (n % 2 == 1) return tmp[n / 2];
    return 0.5f * (tmp[n / 2 - 1] + tmp[n / 2]);
}

static float computeMean(const float *arr, int n) {
    float s = 0.0f;
    for (int i = 0; i < n; i++) s += arr[i];
    return s / (float)n;
}

void tinyml_task(void *pvParameters) {
    Serial.println("[TinyML] 5-Sample Stability Gatekeeper & Virtual Light Sensor started.");
    vTaskDelay(pdMS_TO_TICKS(2500));

    float winT[TINYML_WIN_SIZE] = { 0 };
    float winH[TINYML_WIN_SIZE] = { 0 };
    int count = 0;
    int idx = 0;
    int consecutiveSpikes = 0;

    while (1) {
        float rawT = glob_temperature;
        float rawH = glob_humidity;

        if (rawT == 0.0f && rawH == 0.0f) {
            vTaskDelay(pdMS_TO_TICKS(1000));
            continue;
        }

        // Lưu vào cửa sổ 5 mẫu (tạm thời kiểm tra spike trước khi ghi đè)
        float medT = (count > 0) ? computeMedian(winT, count) : rawT;
        float medH = (count > 0) ? computeMedian(winH, count) : rawH;

        bool outOfRange = isnan(rawT) || isnan(rawH) ||
                          rawT < 0.0f || rawT > 60.0f ||
                          rawH < 5.0f || rawH > 100.0f;
        bool isSpike = (count >= 3) &&
                       (fabsf(rawT - medT) > 4.0f || fabsf(rawH - medH) > 15.0f);

        // Nếu giá trị mới hợp lệ lặp lại >= 3 lần liên tiếp -> môi trường thực sự đã đổi (hết nóng/hết ẩm)
        if (!outOfRange && isSpike) {
            consecutiveSpikes++;
            if (consecutiveSpikes >= 3) {
                count = 0;
                idx = 0;
                consecutiveSpikes = 0;
                isSpike = false;
            }
        } else {
            consecutiveSpikes = 0;
        }

        String sigStatus = "Stable";
        float selectedT = rawT;
        float selectedH = rawH;
        float dT = 0.0f;
        float dH = 0.0f;

        if (outOfRange || isSpike) {
            // Mẫu mới bị lỗi/nhiễu -> KHÔNG nhận mẫu nhiễu, giữ lại giá trị trung vị 5 mẫu
            sigStatus = "Sensor_Fault_Noise";
            selectedT = medT;
            selectedH = medH;
        } else {
            // Mẫu hợp lệ -> đẩy vào cửa sổ 5 mẫu
            winT[idx] = rawT;
            winH[idx] = rawH;
            idx = (idx + 1) % TINYML_WIN_SIZE;
            if (count < TINYML_WIN_SIZE) count++;

            int oldestIdx = (count < TINYML_WIN_SIZE) ? 0 : idx;
            dT = rawT - winT[oldestIdx];
            dH = rawH - winH[oldestIdx];

            float minT = winT[0], maxT = winT[0];
            float minH = winH[0], maxH = winH[0];
            for (int i = 1; i < count; i++) {
                if (winT[i] < minT) minT = winT[i];
                if (winT[i] > maxT) maxT = winT[i];
                if (winH[i] < minH) minH = winH[i];
                if (winH[i] > maxH) maxH = winH[i];
            }
            float rangeT = maxT - minT;
            float rangeH = maxH - minH;

            if (dT >= 0.8f) {
                // Nhiệt độ đang tăng nhanh thực sự -> chọn mẫu mới nhất để phản ứng kịp thời
                sigStatus = "Rapid_Heat_Surge";
                selectedT = rawT;
                selectedH = rawH;
            } else if (dH >= 4.0f) {
                // Độ ẩm đang tăng nhanh thực sự -> chọn mẫu mới nhất
                sigStatus = "Rapid_Humid_Spike";
                selectedT = rawT;
                selectedH = rawH;
            } else if (rangeT < 0.8f && rangeH < 4.0f) {
                // Cả 5 mẫu đều ổn định -> chọn trung bình 5 mẫu để mượt dữ liệu
                sigStatus = "Stable";
                selectedT = computeMean(winT, count);
                selectedH = computeMean(winH, count);
            } else {
                // Dao động nhẹ -> chọn trung vị 5 mẫu để chống nhiễu cục bộ
                sigStatus = "Fluctuating";
                selectedT = computeMedian(winT, count);
                selectedH = computeMedian(winH, count);
            }
        }

        glob_signal_status = sigStatus;
        glob_clean_temperature = selectedT;
        glob_clean_humidity = selectedH;

        // Bước 2: Chạy Virtual Light Sensor (MLP 5->32->16->4) trên giá trị sạch đã chọn
        if (sigStatus != "Sensor_Fault_Noise") {
            String lightLabel = glob_tinyml_label;
            float lightConf = glob_tinyml_conf;

#if USE_EDGE_IMPULSE_MODEL
            float features[] = { selectedT, selectedH, dT, dH };
            signal_t signal;
            if (numpy::signal_from_buffer(features, 4, &signal) == 0) {
                ei_impulse_result_t result = { 0 };
                if (run_classifier(&signal, &result, false) == EI_IMPULSE_OK) {
                    float bestVal = -1.0f;
                    for (size_t ix = 0; ix < EI_CLASSIFIER_LABEL_COUNT; ix++) {
                        if (result.classification[ix].value > bestVal) {
                            bestVal = result.classification[ix].value;
                            lightLabel = String(result.classification[ix].label);
                            lightConf = bestVal;
                        }
                    }
                }
            }
#else
            runTinyMLLightSensor(selectedT, selectedH, dT, dH, lightLabel, lightConf);
#endif
            glob_tinyml_label = lightLabel;
            glob_tinyml_conf = lightConf;
        }

        Serial.printf(
            "[TinyML 5-win] Signal=%s | Selected=(%.1fC, %.1f%%) | Light=%s (%.2f)\n",
            glob_signal_status.c_str(),
            glob_clean_temperature,
            glob_clean_humidity,
            glob_tinyml_label.c_str(),
            glob_tinyml_conf
        );

        vTaskDelay(pdMS_TO_TICKS(3000));
    }
}
