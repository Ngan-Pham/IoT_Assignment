#ifndef __GLOBAL_H__
#define __GLOBAL_H__

#include <Arduino.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/semphr.h"

// ==========================================
// CẤU HÌNH 4 KÊNH RELAY (GPIO 4, 5, 6, 7)
// ==========================================
#define NUM_RELAYS 4

#define RELAY1_PIN 4     // Relay 1 (Quạt đối lưu tán lá)
#define RELAY2_PIN 5     // Relay 2 (Quạt hút thông gió)
#define RELAY3_PIN 6     // Relay 3 (Màn che nắng tự động)
#define RELAY4_PIN 7     // Relay 4 (Máy bơm phun sương / tưới)

// Mức logic kích hoạt Relay:
// - Đa số mạch relay kích mức CAO (HIGH = Bật, LOW = Tắt)
// - Nếu mạch của bạn kích mức THẤP (LOW = Bật, HIGH = Tắt), chỉ cần đổi HIGH thành LOW
#define RELAY_ACTIVE_LEVEL HIGH
#define RELAY_INACTIVE_LEVEL (!RELAY_ACTIVE_LEVEL)

// Chân tương thích ngược với code cũ
#define RELAY_PIN RELAY1_PIN
#define LED_PIN   48     // Đèn LED tích hợp trên bo Yolo:UNO (ESP32-S3)

// Mảng chân và trạng thái toàn cục
extern const uint8_t RELAY_PINS[NUM_RELAYS];
extern bool glob_relay_states[NUM_RELAYS];

// Biến toàn cục cảm biến, TinyML & tương thích cũ
extern float glob_temperature;
extern float glob_humidity;
extern float glob_clean_temperature;
extern float glob_clean_humidity;
extern bool glob_relay_state; // Đồng bộ với Relay 1
extern String glob_signal_status;
extern String glob_tinyml_label;
extern float glob_tinyml_conf;

// Các hàm điều khiển Relay dùng chung
void initRelays();
void setRelay(uint8_t index, bool state);
void toggleRelay(uint8_t index);
void setAllRelays(bool state);

#endif
