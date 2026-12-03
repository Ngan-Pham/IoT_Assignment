#include "tinyml_task.h"
#include "global.h"
#include <math.h>

// Nếu đã export thư viện Arduino từ Edge Impulse và giải nén vào lib/,
// hệ thống sẽ tự động dùng run_classifier() của Edge Impulse.
#if __has_include(<Greenhouse_Microclimate_inferencing.h>)
  #include <Greenhouse_Microclimate_inferencing.h>
  #define USE_EDGE_IMPULSE_MODEL 1
#else
  #define USE_EDGE_IMPULSE_MODEL 0
#endif

#if !USE_EDGE_IMPULSE_MODEL
// Bộ phân loại TinyML nhúng trực tiếp (Softmax Linear/MLP trên chuẩn hóa (T, H))
// Cho phép YoloUNO #1 tự suy luận độc lập không cần mạng ngay cả khi chưa add .zip Edge Impulse
static void runEmbeddedMicroclimateClassifier(float tempC, float humPct, String &outLabel, float &outConf) {
    // Chuẩn hóa đặc trưng quanh tâm vùng tối ưu (T=25°C, H=68%)
    float tNorm = (tempC - 25.0f) / 10.0f;
    float hNorm = (humPct - 68.0f) / 20.0f;

    // Logit cho 3 lớp: [0]=Normal, [1]=Heat_Stress, [2]=High_Humidity_Fungus
    float zNormal = 1.2f - 1.8f * fabsf(tNorm) - 1.6f * fabsf(hNorm);
    float zHeat   = -2.5f + 4.8f * tNorm - 0.6f * hNorm;
    float zFungus = -2.4f - 0.5f * tNorm + 4.6f * hNorm;

    float maxZ = zNormal;
    if (zHeat > maxZ) maxZ = zHeat;
    if (zFungus > maxZ) maxZ = zFungus;

    float e0 = expf(zNormal - maxZ);
    float e1 = expf(zHeat   - maxZ);
    float e2 = expf(zFungus - maxZ);
    float sum = e0 + e1 + e2;

    float p0 = e0 / sum;
    float p1 = e1 / sum;
    float p2 = e2 / sum;

    if (p1 >= p0 && p1 >= p2) {
        outLabel = "Heat_Stress";
        outConf  = p1;
    } else if (p2 >= p0 && p2 >= p1) {
        outLabel = "High_Humidity_Fungus";
        outConf  = p2;
    } else {
        outLabel = "Normal";
        outConf  = p0;
    }
}
#endif

void tinyml_task(void *pvParameters) {
    Serial.println("[TinyML] On-device Microclimate Classifier started.");
    vTaskDelay(pdMS_TO_TICKS(2500));

    while (1) {
        float t = glob_temperature;
        float h = glob_humidity;

        // Bỏ qua nếu cảm biến chưa đọc lần đầu (giá trị 0.0)
        if (t == 0.0f && h == 0.0f) {
            vTaskDelay(pdMS_TO_TICKS(1000));
            continue;
        }

        String label = "Normal";
        float conf = 1.0f;

#if USE_EDGE_IMPULSE_MODEL
        float features[] = { t, h };
        signal_t signal;
        if (numpy::signal_from_buffer(features, 2, &signal) == 0) {
            ei_impulse_result_t result = { 0 };
            if (run_classifier(&signal, &result, false) == EI_IMPULSE_OK) {
                float bestVal = -1.0f;
                for (size_t ix = 0; ix < EI_CLASSIFIER_LABEL_COUNT; ix++) {
                    if (result.classification[ix].value > bestVal) {
                        bestVal = result.classification[ix].value;
                        label = String(result.classification[ix].label);
                        conf = bestVal;
                    }
                }
            }
        }
#else
        runEmbeddedMicroclimateClassifier(t, h, label, conf);
#endif

        glob_tinyml_label = label;
        glob_tinyml_conf = conf;

        Serial.printf("[TinyML] T=%.1f C, H=%.1f %% -> %s (conf: %.2f)\n",
                      t, h, glob_tinyml_label.c_str(), glob_tinyml_conf);

        vTaskDelay(pdMS_TO_TICKS(3000));
    }
}
