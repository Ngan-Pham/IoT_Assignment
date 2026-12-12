#ifndef __ESPNOW_TASK_H__
#define __ESPNOW_TASK_H__

#include <Arduino.h>

// Cấu trúc gói tin truyền qua ESP-NOW từ Yolo:UNO sang bo 4-Relay
typedef struct __attribute__((packed)) {
  uint8_t relay_states[4]; // 0 = OFF, 1 = ON cho 4 kênh Relay
  float temperature;       // Nhiệt độ hiện tại (để log/hiển thị)
  float humidity;          // Độ ẩm hiện tại
} EspNowRelayPacket;

// Địa chỉ MAC của bo nhận (ESP32-C3 4-Relay: 48:ca:43:e5:c3:68)
extern uint8_t RELAY_BOARD_MAC[6];

// Task chạy trên bo Relay (ESP32-C3): Lắng nghe gói tin ESP-NOW và đóng/ngắt 4 Relay
void espnow_receiver_task(void *pvParameters);

// Task chạy trên bo Yolo:UNO (ESP32-S3): Gửi trạng thái Relay qua ESP-NOW sang bo Relay
void espnow_sender_task(void *pvParameters);

// Hàm gửi trạng thái 4 Relay hiện tại sang bo Relay qua ESP-NOW
bool espnowSendCurrentRelays(float temp, float hum);

#endif

