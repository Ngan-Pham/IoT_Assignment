#include <Arduino.h>
#include "global.h"
#include "relay_test_task.h"
#include "ble_relay_task.h"
#include "temp_humi_monitor.h"
#include "web_server_task.h"

// ============================================================================
// BẢNG CÔNG TẮC CHỌN TÍNH NĂNG (DỄ DÀNG BẬT = 1 / TẮT = 0 THEO Ý MUỐN)
// ============================================================================
// 1. CÔNG TẮC DÀNH CHO BO RELAY (ESP32-C3):
#define MODE_STANDALONE_RELAY_TEST  0   // 1: Chế độ tự động test 4 Relay nhảy tuần tự & qua Serial
#define MODE_BLE_RELAY_SERVER       1   // 1: Bật Bluetooth (BLE Server) trên bo Relay chờ nhận lệnh từ xa

// 2. CÔNG TẮC DÀNH CHO BO YOLO:UNO (ESP32-S3):
#define MODE_BLE_HUB_CLIENT         0   // 1: Bật Bluetooth (BLE Client) trên Yolo:UNO để quét & gửi lệnh sang Relay
#define MODE_WEB_SERVER             0   // 1: Bật Web Server WiFi điều khiển 4 Relay & xem số liệu
#define MODE_TEMP_HUMI_SENSOR       0   // 1: Bật đọc cảm biến nhiệt ẩm DHT20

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
}

void loop() {
  vTaskDelay(pdMS_TO_TICKS(1000));
}
