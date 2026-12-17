#include "espnow_task.h"
#include "global.h"
#include <WiFi.h>
#include <esp_now.h>
#include <esp_wifi.h>

// Địa chỉ MAC thực tế của bo ESP32-C3 4-Relay (đo thực tế trên Serial Monitor COM10)
uint8_t RELAY_BOARD_MAC[6] = {0x9C, 0x9E, 0x6E, 0x15, 0x95, 0xB4};

// ============================================================================
// 1. PHẦN NHẬN (CHẠY TRÊN BO ESP32-C3 4-RELAY)
// ============================================================================
static void onEspNowRecv(const esp_now_recv_info_t *recv_info, const uint8_t *incomingData, int len) {
  if (len != sizeof(EspNowRelayPacket)) {
    Serial.printf("[ESP-NOW Recv] Nhan goi tin sai kich thuoc (%d bytes)\n", len);
    return;
  }

  EspNowRelayPacket pkt;
  memcpy(&pkt, incomingData, sizeof(pkt));

  const uint8_t *mac_addr = recv_info->src_addr;
  Serial.printf("[ESP-NOW Recv] From %02X:%02X:%02X:%02X:%02X:%02X | T=%.1fC, H=%.1f%% | Relays=[%d,%d,%d,%d]\n",
                mac_addr[0], mac_addr[1], mac_addr[2], mac_addr[3], mac_addr[4], mac_addr[5],
                pkt.temperature, pkt.humidity,
                pkt.relay_states[0], pkt.relay_states[1], pkt.relay_states[2], pkt.relay_states[3]);

  for (uint8_t i = 0; i < NUM_RELAYS; i++) {
    bool targetState = (pkt.relay_states[i] != 0);
    if (glob_relay_states[i] != targetState) {
      setRelay(i, targetState);
    }
  }
}

void espnow_receiver_task(void *pvParameters) {
  vTaskDelay(pdMS_TO_TICKS(500));
  WiFi.mode(WIFI_STA);
  WiFi.disconnect();

  // Cố định kênh Wi-Fi Channel 1 để đồng bộ với Yolo:UNO khi chưa nối Router
  esp_wifi_set_channel(1, WIFI_SECOND_CHAN_NONE);

  Serial.println("\n=======================================================");
  Serial.println("  [ESP-NOW RECEIVER] INITIALIZING ON 4-RELAY BOARD     ");
  Serial.print("  Device MAC Address: ");
  Serial.println(WiFi.macAddress());
  Serial.println("=======================================================");

  if (esp_now_init() != ESP_OK) {
    Serial.println("[ESP-NOW Recv] ESP-NOW init failed!");
    vTaskDelete(NULL);
    return;
  }

  esp_now_register_recv_cb(onEspNowRecv);
  Serial.println("[ESP-NOW Recv] Ready to receive 4-relay commands from Yolo:UNO!\n");

  while (1) {
    vTaskDelay(pdMS_TO_TICKS(1000));
  }
}

// ============================================================================
// 2. PHẦN GỬI (CHẠY TRÊN BO YOLO:UNO ESP32-S3)
// ============================================================================
static bool espnow_ready = false;

static void onEspNowSent(const wifi_tx_info_t *tx_info, esp_now_send_status_t status) {
  Serial.printf("[ESP-NOW Send] Delivery status: %s\n",
                status == ESP_NOW_SEND_SUCCESS ? "SUCCESS" : "FAILED");
}

bool espnowSendCurrentRelays(float temp, float hum) {
  if (!espnow_ready) return false;

  EspNowRelayPacket pkt;
  for (uint8_t i = 0; i < NUM_RELAYS; i++) {
    pkt.relay_states[i] = glob_relay_states[i] ? 1 : 0;
  }
  pkt.temperature = temp;
  pkt.humidity = hum;

  esp_err_t res = esp_now_send(RELAY_BOARD_MAC, (uint8_t *)&pkt, sizeof(pkt));
  return (res == ESP_OK);
}

void espnow_sender_task(void *pvParameters) {
  // Chờ Web Server khởi tạo SoftAP (Channel 1) trước để dùng chung chế độ WIFI_AP_STA
  vTaskDelay(pdMS_TO_TICKS(1500));
  if (WiFi.getMode() != WIFI_AP_STA) {
    WiFi.mode(WIFI_AP_STA);
  }
  esp_wifi_set_channel(1, WIFI_SECOND_CHAN_NONE);

  Serial.println("\n=======================================================");
  Serial.println("  [ESP-NOW SENDER] INITIALIZING ON YOLO:UNO HUB        ");
  Serial.println("=======================================================");

  if (esp_now_init() != ESP_OK) {
    Serial.println("[ESP-NOW Send] ESP-NOW init failed!");
    vTaskDelete(NULL);
    return;
  }

  esp_now_register_send_cb(onEspNowSent);

  esp_now_peer_info_t peerInfo = {};
  memcpy(peerInfo.peer_addr, RELAY_BOARD_MAC, 6);
  peerInfo.channel = 0;
  peerInfo.ifidx = WIFI_IF_STA;
  peerInfo.encrypt = false;

  if (esp_now_add_peer(&peerInfo) != ESP_OK) {
    Serial.println("[ESP-NOW Send] Failed to add 4-Relay peer!");
    vTaskDelete(NULL);
    return;
  }

  espnow_ready = true;
  Serial.println("[ESP-NOW Send] 4-Relay peer added successfully!");

  while (1) {
    espnowSendCurrentRelays(glob_temperature, glob_humidity);
    vTaskDelay(pdMS_TO_TICKS(2000));
  }
}

