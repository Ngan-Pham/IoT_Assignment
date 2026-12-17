#ifndef __OTA_TASK_H__
#define __OTA_TASK_H__

#include <Arduino.h>

#if __has_include("secrets.h")
  #include "secrets.h"
#else
  #include "secrets.example.h"
#endif

// ============================================================================
// CẤU HÌNH OTA QUA COREIOT (YoloUNO #5 - Tiêu chí T14)
// ============================================================================
#define OTA_WIFI_SSID       SECRET_WIFI_SSID
#define OTA_WIFI_PASS       SECRET_WIFI_PASS
#define COREIOT_OTA_HOST    "app.coreiot.io"
#define COREIOT_OTA_PORT    1883
#define COREIOT_OTA_TOKEN   SECRET_COREIOT_OTA_TOKEN

#define CURRENT_FW_TITLE    "YoloUNO_Greenhouse_OTA"
#define CURRENT_FW_VERSION  "1.0.2"

// Task B7 (T14): Kết nối Wi-Fi + CoreIOT MQTT và tự động tải cập nhật Firmware OTA
void ota_task(void *pvParameters);

#endif
