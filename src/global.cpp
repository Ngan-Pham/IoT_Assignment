#include "global.h"

float glob_temperature = 0;
float glob_humidity = 0;
float glob_clean_temperature = 0;
float glob_clean_humidity = 0;
bool glob_relay_state = false;
String glob_signal_status = "Stable";
String glob_tinyml_label = "Moderate_Sun";
float glob_tinyml_conf = 1.0f;

const uint8_t RELAY_PINS[NUM_RELAYS] = {RELAY1_PIN, RELAY2_PIN, RELAY3_PIN, RELAY4_PIN};
bool glob_relay_states[NUM_RELAYS] = {false, false, false, false};

void initRelays() {
  for (int i = 0; i < NUM_RELAYS; i++) {
    pinMode(RELAY_PINS[i], OUTPUT);
    digitalWrite(RELAY_PINS[i], RELAY_INACTIVE_LEVEL);
    glob_relay_states[i] = false;
  }
  glob_relay_state = false;
  Serial.println("[Relay] Da khoi tao xong 4 kenh Relay tren GPIO 4, 5, 6, 7 (Trang thai mac dinh: TAT).");
}

void setRelay(uint8_t index, bool state) {
  if (index >= NUM_RELAYS) return;

  glob_relay_states[index] = state;
  digitalWrite(RELAY_PINS[index], state ? RELAY_ACTIVE_LEVEL : RELAY_INACTIVE_LEVEL);

  if (index == 0) {
    glob_relay_state = state;
  }

  Serial.printf("[Relay] Relay %d (GPIO %d) -> %s\n", index + 1, RELAY_PINS[index], state ? "BAT (ON)" : "TAT (OFF)");
}

void toggleRelay(uint8_t index) {
  if (index >= NUM_RELAYS) return;
  setRelay(index, !glob_relay_states[index]);
}

void setAllRelays(bool state) {
  for (int i = 0; i < NUM_RELAYS; i++) {
    setRelay(i, state);
  }
}
