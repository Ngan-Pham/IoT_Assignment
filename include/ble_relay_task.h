#ifndef __BLE_RELAY_TASK_H__
#define __BLE_RELAY_TASK_H__

#include <Arduino.h>

// Định danh UUID chuẩn cho kết nối BLE giữa 2 bo mạch
#define BLE_SERVICE_UUID        "4fafc201-1fb5-459e-8fcc-c5c9c331914b"
#define BLE_CHARACTERISTIC_UUID "beb5483e-36e1-4688-b7f5-ea07361b26a8"
#define BLE_DEVICE_NAME         "Greenhouse_Relay_Node"

// Task BLE Server: Chạy trên bo Relay ESP32-C3 (Chờ nhận lệnh điều khiển)
void ble_relay_server_task(void *pvParameters);

// Task BLE Client: Chạy trên bo Yolo:UNO ESP32-S3 (Quét tìm và gửi lệnh sang bo Relay)
void ble_hub_client_task(void *pvParameters);

// Hàm gửi lệnh qua Bluetooth (được gọi từ Web Server hoặc lệnh Serial của Yolo:UNO)
bool bleSendRelayCommand(const char* cmd);

// Kiểm tra trạng thái kết nối Bluetooth
bool isBleConnected();

#endif
