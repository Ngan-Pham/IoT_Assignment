#include "ble_relay_task.h"
#include "global.h"

#include <BLEDevice.h>
#include <BLEServer.h>
#include <BLEUtils.h>
#include <BLE2902.h>
#include <BLEScan.h>
#include <BLEAdvertisedDevice.h>

// ============================================================================
// 1. PHẦN BLE SERVER (CHẠY TRÊN BO RELAY ESP32-C3)
// ============================================================================
static bool server_client_connected = false;

class MyServerCallbacks : public BLEServerCallbacks {
  void onConnect(BLEServer* pServer) {
    server_client_connected = true;
    Serial.println("\n[BLE Server] -> Yolo:UNO Hub da ket noi thanh cong!");
  }
  void onDisconnect(BLEServer* pServer) {
    server_client_connected = false;
    Serial.println("\n[BLE Server] -> Yolo:UNO da ngat ket noi! Phat lai quang cao...");
    BLEDevice::startAdvertising();
  }
};

class RelayWriteCallbacks : public BLECharacteristicCallbacks {
  void onWrite(BLECharacteristic *pChar) {
    String val = pChar->getValue().c_str();
    val.trim();
    if (val.length() == 0) return;

    Serial.printf("[BLE Server] Nhan lenh tu Bluetooth: '%s'\n", val.c_str());

    if (val == "1_ON")       setRelay(0, true);
    else if (val == "1_OFF")  setRelay(0, false);
    else if (val == "2_ON")   setRelay(1, true);
    else if (val == "2_OFF")  setRelay(1, false);
    else if (val == "3_ON")   setRelay(2, true);
    else if (val == "3_OFF")  setRelay(2, false);
    else if (val == "4_ON")   setRelay(3, true);
    else if (val == "4_OFF")  setRelay(3, false);
    else if (val == "ALL_ON") setAllRelays(true);
    else if (val == "ALL_OFF")setAllRelays(false);
    else if (val == "1")      toggleRelay(0);
    else if (val == "2")      toggleRelay(1);
    else if (val == "3")      toggleRelay(2);
    else if (val == "4")      toggleRelay(3);
    else {
      Serial.printf("[BLE Server] Lenh khong xac dinh: '%s'\n", val.c_str());
    }
  }
};

void ble_relay_server_task(void *pvParameters) {
  vTaskDelay(pdMS_TO_TICKS(1000));
  Serial.println("\n=======================================================");
  Serial.println("  [BLE SERVER] DANG KHOI TAO BLUETOOTH TREN BO RELAY   ");
  Serial.println("=======================================================");

  BLEDevice::init(BLE_DEVICE_NAME);
  BLEServer *pServer = BLEDevice::createServer();
  pServer->setCallbacks(new MyServerCallbacks());

  BLEService *pService = pServer->createService(BLE_SERVICE_UUID);
  BLECharacteristic *pCharacteristic = pService->createCharacteristic(
                                         BLE_CHARACTERISTIC_UUID,
                                         BLECharacteristic::PROPERTY_READ |
                                         BLECharacteristic::PROPERTY_WRITE
                                       );
  pCharacteristic->setCallbacks(new RelayWriteCallbacks());
  pService->start();

  BLEAdvertising *pAdvertising = BLEDevice::getAdvertising();
  pAdvertising->addServiceUUID(BLE_SERVICE_UUID);
  pAdvertising->setScanResponse(true);
  BLEDevice::startAdvertising();

  Serial.printf("[BLE Server] Phat song thanh cong! Ten: '%s'\n", BLE_DEVICE_NAME);
  Serial.println("[BLE Server] Dang cho bo Yolo:UNO ket noi den de dieu khien 4 Relay...\n");

  while (1) {
    vTaskDelay(pdMS_TO_TICKS(1000));
  }
}

// ============================================================================
// 2. PHẦN BLE CLIENT (CHẠY TRÊN BO YOLO:UNO ESP32-S3)
// ============================================================================
static BLEAdvertisedDevice* targetDevice = nullptr;
static BLERemoteCharacteristic* pRemoteChar = nullptr;
static bool client_connected = false;
static bool ready_to_connect = false;

class MyAdvertisedDeviceCallbacks : public BLEAdvertisedDeviceCallbacks {
  void onResult(BLEAdvertisedDevice advertisedDevice) {
    if (advertisedDevice.haveServiceUUID() && 
        advertisedDevice.isAdvertisingService(BLEUUID(BLE_SERVICE_UUID))) {
      BLEDevice::getScan()->stop();
      targetDevice = new BLEAdvertisedDevice(advertisedDevice);
      ready_to_connect = true;
      Serial.println("\n[BLE Client] -> Da tim thay bo Relay Greenhouse! Chuan bi ket noi...");
    }
  }
};

static bool connectToRelayServer() {
  if (targetDevice == nullptr) return false;

  Serial.println("[BLE Client] Dang thiet lap ket noi voi bo Relay...");
  BLEClient* pClient = BLEDevice::createClient();
  if (!pClient->connect(targetDevice)) {
    Serial.println("[BLE Client] Ket noi that bai! Se thu lai sau.");
    return false;
  }

  BLERemoteService* pRemoteService = pClient->getService(BLE_SERVICE_UUID);
  if (pRemoteService == nullptr) {
    Serial.println("[BLE Client] Khong tim thay Service UUID!");
    pClient->disconnect();
    return false;
  }

  pRemoteChar = pRemoteService->getCharacteristic(BLE_CHARACTERISTIC_UUID);
  if (pRemoteChar == nullptr) {
    Serial.println("[BLE Client] Khong tim thay Characteristic UUID!");
    pClient->disconnect();
    return false;
  }

  client_connected = true;
  Serial.println("[BLE Client] -> KET NOI BLUETOOTH THANH CONG! Co the gui lenh dieu khien Relay.");
  return true;
}

bool bleSendRelayCommand(const char* cmd) {
  if (client_connected && pRemoteChar != nullptr) {
    Serial.printf("[BLE Client] Dang ban lenh qua Bluetooth -> '%s'\n", cmd);
    pRemoteChar->writeValue(cmd);
    return true;
  }
  return false;
}

bool isBleConnected() {
  return client_connected || server_client_connected;
}

void ble_hub_client_task(void *pvParameters) {
  vTaskDelay(pdMS_TO_TICKS(1000));
  Serial.println("\n=======================================================");
  Serial.println("  [BLE CLIENT] KHOI DONG QUET BLUETOOTH TREN YOLO:UNO  ");
  Serial.println("=======================================================");

  BLEDevice::init("YoloUNO_Central_Hub");
  BLEScan* pScan = BLEDevice::getScan();
  pScan->setAdvertisedDeviceCallbacks(new MyAdvertisedDeviceCallbacks());
  pScan->setInterval(1349);
  pScan->setWindow(449);
  pScan->setActiveScan(true);

  pScan->start(5, false);

  uint8_t test_step = 0;

  while (1) {
    if (ready_to_connect) {
      ready_to_connect = false;
      connectToRelayServer();
    }

    // Neu chua ket noi duoc, dinh ky quet lai moi 6 giay
    if (!client_connected) {
      Serial.println("[BLE Client] Dang quet tim bo Relay qua Bluetooth...");
      pScan->start(5, false);
      vTaskDelay(pdMS_TO_TICKS(6000));
      continue;
    }

    // Khi da ket noi: Tu dong test gui lenh bat tat Relay qua Bluetooth moi 3 giay de bieu dien
    
    /*
    switch (test_step) {
      case 0: bleSendRelayCommand("1_ON"); break;
      case 1: bleSendRelayCommand("2_ON"); break;
      case 2: bleSendRelayCommand("3_ON"); break;
      case 3: bleSendRelayCommand("4_ON"); break;
      case 4: bleSendRelayCommand("ALL_OFF"); break;
      case 5: bleSendRelayCommand("ALL_ON"); break;
      case 6: bleSendRelayCommand("ALL_OFF"); break;
    }
    test_step = (test_step + 1) % 7;
    */ 

    vTaskDelay(pdMS_TO_TICKS(1000));
  }
}
