#ifndef __OTA_TASK_H__
#define __OTA_TASK_H__

#include <Arduino.h>

// ============================================================================
// CẤU HÌNH OTA QUA COREIOT (YoloUNO #5 - Tiêu chí T14)
// ============================================================================
#define OTA_WIFI_SSID       "YOUR_WIFI_SSID"
#define OTA_WIFI_PASS       "YOUR_WIFI_PASSWORD"
#define COREIOT_OTA_HOST    "app.coreiot.io"
#define COREIOT_OTA_PORT    1883
#define COREIOT_OTA_TOKEN   "YOUR_COREIOT_OTA_DEVICE_TOKEN"

#define CURRENT_FW_TITLE    "YoloUNO_Greenhouse_OTA"
#define CURRENT_FW_VERSION  "1.0.0"

// Task B7 (T14): Kết nối Wi-Fi + CoreIOT MQTT và tự động tải cập nhật Firmware OTA
void ota_task(void *pvParameters);

#endif
