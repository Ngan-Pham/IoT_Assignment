#include "ota_task.h"
#include <WiFi.h>
#include <PubSubClient.h>
#include <Update.h>

static WiFiClient otaWifiClient;
static PubSubClient otaMqtt(otaWifiClient);

static const size_t OTA_CHUNK_SIZE = 2048;

static bool otaInProgress = false;
static String targetFwTitle = "";
static String targetFwVersion = "";
static size_t targetFwSize = 0;
static size_t receivedBytes = 0;
static int currentChunkIdx = 0;
static int requestId = 1;

static void publishFwState(const char *state) {
    char buf[192];
    snprintf(buf, sizeof(buf),
             "{\"current_fw_title\":\"%s\",\"current_fw_version\":\"%s\",\"fw_state\":\"%s\"}",
             CURRENT_FW_TITLE, CURRENT_FW_VERSION, state);
    otaMqtt.publish("v1/devices/me/telemetry", buf);
}

static String extractAttrString(const String &json, const char *key) {
    String pat = String("\"") + key + "\"";
    int k = json.indexOf(pat);
    if (k < 0) return "";
    int c = json.indexOf(':', k + pat.length());
    if (c < 0) return "";
    int q1 = json.indexOf('"', c + 1);
    if (q1 < 0) return "";
    int q2 = json.indexOf('"', q1 + 1);
    if (q2 < 0) return "";
    return json.substring(q1 + 1, q2);
}

static long extractAttrLong(const String &json, const char *key) {
    String pat = String("\"") + key + "\"";
    int k = json.indexOf(pat);
    if (k < 0) return -1;
    int c = json.indexOf(':', k + pat.length());
    if (c < 0) return -1;
    String rest = json.substring(c + 1);
    rest.trim();
    return rest.toInt();
}

static void requestNextChunk() {
    char topic[64];
    char payload[16];
    snprintf(topic, sizeof(topic), "v2/fw/request/%d/chunk/%d", requestId, currentChunkIdx);
    snprintf(payload, sizeof(payload), "%u", (unsigned)OTA_CHUNK_SIZE);
    otaMqtt.publish(topic, payload);
}

static void startOtaDownload(const String &title, const String &version, size_t fwSize) {
    if (otaInProgress) return;
    if (title.length() == 0 || version.length() == 0 || fwSize == 0) return;
    if (title == CURRENT_FW_TITLE && version == CURRENT_FW_VERSION) {
        Serial.println("[OTA] Firmware is already up to date.");
        return;
    }

    Serial.printf("[OTA] New firmware detected: %s v%s (%u bytes)\n",
                  title.c_str(), version.c_str(), (unsigned)fwSize);

    if (!Update.begin(fwSize)) {
        Serial.printf("[OTA] Update.begin failed: %s\n", Update.errorString());
        publishFwState("FAILED");
        return;
    }

    otaInProgress = true;
    targetFwTitle = title;
    targetFwVersion = version;
    targetFwSize = fwSize;
    receivedBytes = 0;
    currentChunkIdx = 0;
    requestId++;

    publishFwState("DOWNLOADING");
    requestNextChunk();
}

static void otaMqttCallback(char *topic, byte *payload, unsigned int length) {
    String topicStr(topic);

    // 1. Nhận chunk nhị phân từ CoreIOT OTA: v2/fw/response/<reqId>/chunk/<chunkIdx>
    if (topicStr.startsWith("v2/fw/response/")) {
        if (!otaInProgress) return;

        size_t written = Update.write(payload, length);
        if (written != length) {
            Serial.printf("[OTA] Write error: %s\n", Update.errorString());
            Update.abort();
            otaInProgress = false;
            publishFwState("FAILED");
            return;
        }

        receivedBytes += written;
        Serial.printf("[OTA] Progress: %u / %u bytes\n",
                      (unsigned)receivedBytes, (unsigned)targetFwSize);

        if (receivedBytes < targetFwSize) {
            currentChunkIdx++;
            requestNextChunk();
        } else {
            publishFwState("DOWNLOADED");
            if (Update.end(true)) {
                Serial.println("[OTA] Update verified & flashed! Rebooting...");
                publishFwState("UPDATED");
                otaMqtt.loop();
                delay(1000);
                ESP.restart();
            } else {
                Serial.printf("[OTA] Update.end failed: %s\n", Update.errorString());
                otaInProgress = false;
                publishFwState("FAILED");
            }
        }
        return;
    }

    // 2. Nhận Shared Attributes chứa thông tin firmware mới từ CoreIOT
    if (topicStr.startsWith("v1/devices/me/attributes")) {
        String body;
        body.reserve(length + 1);
        for (unsigned int i = 0; i < length; i++) {
            body += (char)payload[i];
        }
        String fwTitle = extractAttrString(body, "fw_title");
        String fwVer   = extractAttrString(body, "fw_version");
        long fwSize    = extractAttrLong(body, "fw_size");

        if (fwTitle.length() > 0 && fwVer.length() > 0 && fwSize > 0) {
            startOtaDownload(fwTitle, fwVer, (size_t)fwSize);
        }
    }
}

static void ensureWifiAndMqtt() {
    if (WiFi.status() != WL_CONNECTED) {
        Serial.printf("[OTA] Connecting WiFi '%s'...\n", OTA_WIFI_SSID);
        WiFi.mode(WIFI_STA);
        WiFi.begin(OTA_WIFI_SSID, OTA_WIFI_PASS);
        int tries = 0;
        while (WiFi.status() != WL_CONNECTED && tries < 20) {
            vTaskDelay(pdMS_TO_TICKS(500));
            tries++;
        }
        if (WiFi.status() == WL_CONNECTED) {
            Serial.printf("[OTA] WiFi connected. IP: %s\n", WiFi.localIP().toString().c_str());
        } else {
            Serial.println("[OTA] WiFi connection timeout, retrying later...");
            return;
        }
    }

    if (!otaMqtt.connected()) {
        otaMqtt.setServer(COREIOT_OTA_HOST, COREIOT_OTA_PORT);
        otaMqtt.setBufferSize(OTA_CHUNK_SIZE + 256);
        otaMqtt.setCallback(otaMqttCallback);

        Serial.println("[OTA] Connecting to CoreIOT MQTT...");
        if (otaMqtt.connect("YoloUNO_OTA_Client", COREIOT_OTA_TOKEN, NULL)) {
            Serial.println("[OTA] Connected to CoreIOT!");
            otaMqtt.subscribe("v1/devices/me/attributes");
            otaMqtt.subscribe("v1/devices/me/attributes/response/+");
            otaMqtt.subscribe("v2/fw/response/+/chunk/+");
            publishFwState("UPDATED");
            // Chủ động hỏi lại CoreIOT xem có bản firmware nào đang chờ không
            otaMqtt.publish("v1/devices/me/attributes/request/1",
                            "{\"sharedKeys\":\"fw_title,fw_version,fw_size,fw_checksum,fw_checksum_algorithm\"}");
        } else {
            Serial.printf("[OTA] MQTT connect failed, rc=%d\n", otaMqtt.state());
        }
    }
}

void ota_task(void *pvParameters) {
    Serial.printf("[OTA] CoreIOT OTA Task started (%s v%s)\n",
                  CURRENT_FW_TITLE, CURRENT_FW_VERSION);

    unsigned long lastHeartbeat = 0;
    while (1) {
        ensureWifiAndMqtt();
        if (otaMqtt.connected()) {
            otaMqtt.loop();
        }
        if (!otaInProgress && millis() - lastHeartbeat >= 5000) {
            lastHeartbeat = millis();
            Serial.printf("[OTA] Heartbeat | WiFi=%s | MQTT=%s | FW=%s v%s\n",
                          WiFi.status() == WL_CONNECTED ? "OK" : "OFF",
                          otaMqtt.connected() ? "CONNECTED" : "OFF",
                          CURRENT_FW_TITLE, CURRENT_FW_VERSION);
        }
        vTaskDelay(pdMS_TO_TICKS(otaInProgress ? 20 : 500));
    }
}
