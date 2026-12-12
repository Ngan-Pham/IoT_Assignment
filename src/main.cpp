#include <Arduino.h>
#include "global.h"
#include "relay_test_task.h"
#include "ble_relay_task.h"
#include "temp_humi_monitor.h"
#include "web_server_task.h"
#include "espnow_task.h"

// ============================================================================
// BẢNG CÔNG TẮC CHỌN TÍNH NĂNG (TỰ ĐỘNG PHÂN BIỆT BO RELAY C3 VÀ YOLO:UNO S3)
// ============================================================================
#if defined(CONFIG_IDF_TARGET_ESP32C3)
  // 1. CÔNG TẮC DÀNH CHO BO 4-RELAY (ESP32-C3):
  #define MODE_STANDALONE_RELAY_TEST  1   // 1: Test đóng/ngắt 4 Relay tự động & qua Serial Monitor
  #define MODE_BLE_RELAY_SERVER       0   // 1: Bật Bluetooth (BLE Server) chờ lệnh từ Yolo:UNO (T03)
  #define MODE_ESPNOW_RECEIVER        0   // 1: Bật nhận lệnh ESP-NOW từ Yolo:UNO (T06)

  #define MODE_BLE_HUB_CLIENT         0
  #define MODE_WEB_SERVER             0
  #define MODE_TEMP_HUMI_SENSOR       0
  #define MODE_ESPNOW_SENDER          0
#else
  // 2. CÔNG TẮC DÀNH CHO BO YOLO:UNO (ESP32-S3):
  #define MODE_STANDALONE_RELAY_TEST  0
  #define MODE_BLE_RELAY_SERVER       0
  #define MODE_ESPNOW_RECEIVER        0

  #define MODE_BLE_HUB_CLIENT         1   // 1: Quét & gửi lệnh BLE sang bo Relay (T03)
  #define MODE_WEB_SERVER             1   // 1: Bật Web Server WiFi điều khiển & xem số liệu (T07)
  #define MODE_TEMP_HUMI_SENSOR       1   // 1: Đọc cảm biến nhiệt ẩm DHT20
  #define MODE_ESPNOW_SENDER          0   // 1: Gửi lệnh ESP-NOW sang bo Relay (T06)
#endif

// Đèn NeoPixel RGB chỉ có trên bo Yolo:UNO (ESP32-S3)
#if defined(CONFIG_IDF_TARGET_ESP32S3)
#include <Adafruit_NeoPixel.h>
#define NEO_PIN 45
#define LED_COUNT 1 

void neo_blinky(void *pvParameters){
    Adafruit_NeoPixel strip(LED_COUNT, NEO_PIN, NEO_GRB + NEO_KHZ800);
    strip.begin();
    strip.clear();
    strip.show();

    while(1) {                          
        strip.setPixelColor(0, strip.Color(0, 100, 0)); // Xanh lá: Hoạt động bình thường
        strip.show();
        vTaskDelay(pdMS_TO_TICKS(1000));

        strip.setPixelColor(0, strip.Color(0, 0, 0));   // Tắt
        strip.show();
        vTaskDelay(pdMS_TO_TICKS(1000));
    }
}
#endif

void setup() {
  Serial.begin(115200);
  delay(1000);
  Serial.println("\n=======================================================");
  Serial.println("     HỆ THỐNG VI KHÍ HẬU NHÀ KÍNH THÔNG MINH IOT       ");
  Serial.println("=======================================================");

  // 1. Luôn khởi tạo 4 chân Relay an toàn (GPIO 4, 5, 6, 7)
  initRelays();

  // 2. Chớp đèn LED trên bo Yolo:UNO (nếu nạp vào ESP32-S3)
  #if defined(CONFIG_IDF_TARGET_ESP32S3)
  xTaskCreate(neo_blinky, "NEO Control", 2048, NULL, 1, NULL);
  #endif

  // 3. Khởi tạo các Task FreeRTOS theo công tắc bật/tắt ở trên:
  #if MODE_STANDALONE_RELAY_TEST
  xTaskCreate(relay_test_task, "Relay Test Task", 4096, NULL, 2, NULL);
  #endif

  #if MODE_BLE_RELAY_SERVER
  xTaskCreate(ble_relay_server_task, "BLE Relay Server", 4096, NULL, 2, NULL);
  #endif

  #if MODE_BLE_HUB_CLIENT
  xTaskCreate(ble_hub_client_task, "BLE Hub Client", 4096, NULL, 2, NULL);
  #endif

  #if MODE_TEMP_HUMI_SENSOR
  xTaskCreate(temp_humi_monitor, "TEMP and HUMI", 4096, NULL, 2, NULL);
  #endif

  #if MODE_WEB_SERVER
  xTaskCreate(web_server_task, "Web Server", 4096, NULL, 2, NULL);
  #endif

  #if MODE_ESPNOW_RECEIVER
  xTaskCreate(espnow_receiver_task, "ESP-NOW Receiver", 4096, NULL, 2, NULL);
  #endif

  #if MODE_ESPNOW_SENDER
  xTaskCreate(espnow_sender_task, "ESP-NOW Sender", 4096, NULL, 2, NULL);
  #endif
}

void loop() {
  vTaskDelay(pdMS_TO_TICKS(1000));
}
