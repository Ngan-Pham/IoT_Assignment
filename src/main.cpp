#include <Arduino.h>
#include "global.h"
#include "relay_test_task.h"
#include "ble_relay_task.h"
#include "temp_humi_monitor.h"
#include "web_server_task.h"
#include "serial_gateway_task.h"
#include "tinyml_task.h"
#include "ota_task.h"
#include "espnow_task.h"

// ============================================================================
// CHỌN MẠCH NẠP CODE (TỰ ĐỘNG THEO ENV TRONG platformio.ini)
// - Chọn env [yolo_uno]       -> tự bật TARGET_BOARD_YOLO_UNO
// - Chọn env [yolo_uno_ota]   -> tự bật TARGET_BOARD_YOLO_UNO_OTA (chế độ OTA)
// - Chọn env [esp32-c3-relay] -> tự bật TARGET_BOARD_RELAY_4CH
// - Chọn env [esp32-relay]    -> tự bật TARGET_BOARD_RELAY_4CH
// ============================================================================
#if !defined(TARGET_BOARD_YOLO_UNO) && !defined(TARGET_BOARD_YOLO_UNO_OTA) && !defined(TARGET_BOARD_RELAY_4CH)
  #define TARGET_BOARD_YOLO_UNO
#endif

// ============================================================================
// TÍNH NĂNG TRÊN MẠCH 1 - YOLO:UNO (ESP32-S3)
// ============================================================================
#ifdef TARGET_BOARD_YOLO_UNO
  #define RUN_TEMP_HUMI_SENSOR      // Đọc cảm biến nhiệt ẩm DHT20 (I2C GPIO 11, 12)
  #define RUN_TINYML_CLASSIFIER     // Suy luận TinyML phân loại trạng thái vi khí hậu (T04, T05)
  #define RUN_BLE_HUB_CLIENT        // Quét & gửi lệnh điều khiển qua BLE sang bo Relay (T03)
  #define RUN_WEB_SERVER            // Phát Wi-Fi AP & Web Greenhouse Gateway tại 192.168.4.1 (T07)
  #define RUN_SERIAL_GATEWAY        // Gửi JSON qua USB Serial cho gateway.py lên CoreIOT & nhận RPC (T08)
  #define RUN_ESPNOW_SENDER         // Gửi đồng bộ trạng thái & lệnh ESP-NOW sang bo Relay song song BLE/Web (T06)
#endif

#ifdef TARGET_BOARD_YOLO_UNO_OTA
  #define RUN_OTA_UPDATE            // Bật tự động khi chọn env [yolo_uno_ota] (T14)
#endif

// ============================================================================
// TÍNH NĂNG TRÊN MẠCH 2 - BO RELAY 4 KÊNH (ESP32-C3 / QSZNTEC)
// ============================================================================
#ifdef TARGET_BOARD_RELAY_4CH
   #define RUN_BLE_RELAY_SERVER      // Chạy BLE Server chờ nhận lệnh đóng/ngắt 4 Relay từ Yolo:UNO Hub
  #define RUN_ESPNOW_RECEIVER       // Nhận lệnh ESP-NOW từ Yolo:UNO song song với BLE Server (T06)
  // #define RUN_RELAY_SELF_TEST    // Chỉ bật nếu muốn test Relay tự động đóng/ngắt tuần tự qua Serial
#endif

// Đèn NeoPixel RGB chỉ có trên bo Yolo:UNO (ESP32-S3)
#if defined(CONFIG_IDF_TARGET_ESP32S3)
#include <Adafruit_NeoPixel.h>
#define NEO_PIN 45
#define LED_COUNT 1

void neo_blinky(void *pvParameters) {
    Adafruit_NeoPixel strip(LED_COUNT, NEO_PIN, NEO_GRB + NEO_KHZ800);
    strip.begin();
    strip.clear();
    strip.show();

    while (1) {
        strip.setPixelColor(0, strip.Color(0, 100, 0));
        strip.show();
        vTaskDelay(pdMS_TO_TICKS(1000));

        strip.setPixelColor(0, strip.Color(0, 0, 0));
        strip.show();
        vTaskDelay(pdMS_TO_TICKS(1000));
    }
}
#endif

void setup() {
  Serial.begin(115200);
  while (!Serial && millis() < 2500);
  delay(500);
  Serial.println("\n=======================================================");
  Serial.println("      SMART GREENHOUSE MICROCLIMATE IOT SYSTEM         ");
  Serial.println("=======================================================");

  // Khởi tạo an toàn 4 chân Relay (GPIO 4, 5, 6, 7)
  initRelays();

#if defined(CONFIG_IDF_TARGET_ESP32S3)
  xTaskCreate(neo_blinky, "NEO Control", 2048, NULL, 1, NULL);
#endif

  // ---------------- MẠCH 1: YOLO:UNO HUB ----------------
#ifdef RUN_TEMP_HUMI_SENSOR
  xTaskCreate(temp_humi_monitor, "TEMP and HUMI", 4096, NULL, 2, NULL);
#endif

#ifdef RUN_TINYML_CLASSIFIER
  xTaskCreate(tinyml_task, "TinyML Task", 4096, NULL, 2, NULL);
#endif

#ifdef RUN_BLE_HUB_CLIENT
  xTaskCreate(ble_hub_client_task, "BLE Hub Client", 4096, NULL, 2, NULL);
#endif

#ifdef RUN_WEB_SERVER
  xTaskCreate(web_server_task, "Web Server", 4096, NULL, 2, NULL);
#endif

#ifdef RUN_SERIAL_GATEWAY
  xTaskCreate(serial_gateway_task, "Serial Gateway", 4096, NULL, 2, NULL);
#endif

#ifdef RUN_ESPNOW_SENDER
  xTaskCreate(espnow_sender_task, "ESP-NOW Sender", 4096, NULL, 2, NULL);
#endif

#ifdef RUN_OTA_UPDATE
  xTaskCreate(ota_task, "CoreIOT OTA", 6144, NULL, 2, NULL);
#endif

  // ---------------- MẠCH 2: BO RELAY 4 KÊNH ----------------
#ifdef RUN_BLE_RELAY_SERVER
  xTaskCreate(ble_relay_server_task, "BLE Relay Server", 4096, NULL, 2, NULL);
#endif

#ifdef RUN_ESPNOW_RECEIVER
  xTaskCreate(espnow_receiver_task, "ESP-NOW Receiver", 4096, NULL, 2, NULL);
#endif

#ifdef RUN_RELAY_SELF_TEST
  xTaskCreate(relay_test_task, "Relay Test Task", 4096, NULL, 2, NULL);
#endif
}

void loop() {
  vTaskDelay(pdMS_TO_TICKS(1000));
}