#include "relay_test_task.h"

static bool auto_mode = true;

static void printHelpMenu() {
  Serial.println("\n=======================================================");
  Serial.println("         CHUONG TRINH KIEM TRA 4 KENH RELAY           ");
  Serial.println("               (GPIO 4, 5, 6, 7)                      ");
  Serial.println("=======================================================");
  Serial.println(" [CHE DO 1] TU DONG (AUTO MODE - Dang chay):");
  Serial.println("   Moi 1 giay lan luot dong/ngat tung Relay de test.");
  Serial.println("-------------------------------------------------------");
  Serial.println(" [CHE DO 2] DIEU KHIEN BANG TAY QUA SERIAL MONITOR:");
  Serial.println("   - Go '1 on'  hoac '1 off'  : Bat/Tat Relay 1 (GPIO 4)");
  Serial.println("   - Go '2 on'  hoac '2 off'  : Bat/Tat Relay 2 (GPIO 5)");
  Serial.println("   - Go '3 on'  hoac '3 off'  : Bat/Tat Relay 3 (GPIO 6)");
  Serial.println("   - Go '4 on'  hoac '4 off'  : Bat/Tat Relay 4 (GPIO 7)");
  Serial.println("   - Go 'all on' hoac 'all off': Bat/Tat tat ca 4 Relay");
  Serial.println("   - Go '1', '2', '3', '4'    : Dao trang thai Relay do");
  Serial.println("   - Go 'auto'                : Quay lai che do tu dong");
  Serial.println("   - Go 'manual'              : Dung tu dong, giu nguyen trang thai");
  Serial.println("=======================================================\n");
}

static void handleSerialCommand(String cmd) {
  cmd.trim();
  cmd.toLowerCase();
  if (cmd.length() == 0) return;

  if (cmd == "help" || cmd == "?") {
    printHelpMenu();
    return;
  }

  if (cmd == "auto") {
    auto_mode = true;
    Serial.println("[Test Task] -> DA CHUYEN SANG CHE DO TU DONG (AUTO).");
    return;
  }

  if (cmd == "manual") {
    auto_mode = false;
    Serial.println("[Test Task] -> DA TAM DUNG TU DONG (MANUAL MODE).");
    return;
  }

  // Khi nguoi dung go lenh dieu khien truc tiep, tu dong chuyen sang MANUAL
  auto_mode = false;

  if (cmd == "all on") {
    setAllRelays(true);
    Serial.println("[Manual] -> DA BAT TAT CA 4 RELAY.");
  } else if (cmd == "all off") {
    setAllRelays(false);
    Serial.println("[Manual] -> DA TAT TAT CA 4 RELAY.");
  } else if (cmd == "1 on") {
    setRelay(0, true);
  } else if (cmd == "1 off") {
    setRelay(0, false);
  } else if (cmd == "2 on") {
    setRelay(1, true);
  } else if (cmd == "2 off") {
    setRelay(1, false);
  } else if (cmd == "3 on") {
    setRelay(2, true);
  } else if (cmd == "3 off") {
    setRelay(2, false);
  } else if (cmd == "4 on") {
    setRelay(3, true);
  } else if (cmd == "4 off") {
    setRelay(3, false);
  } else if (cmd == "1") {
    toggleRelay(0);
  } else if (cmd == "2") {
    toggleRelay(1);
  } else if (cmd == "3") {
    toggleRelay(2);
  } else if (cmd == "4") {
    toggleRelay(3);
  } else {
    Serial.printf("[Test Task] Lenh khong hop le: '%s'. Go 'help' de xem cu phap.\n", cmd.c_str());
  }
}

void relay_test_task(void *pvParameters) {
  // Cho Serial on dinh truoc khi in menu
  vTaskDelay(pdMS_TO_TICKS(1500));
  printHelpMenu();

  uint8_t auto_step = 0;
  String serial_buf = "";

  while (1) {
    // 1. Kiem tra va doc lenh tu Serial Monitor
    while (Serial.available() > 0) {
      char c = (char)Serial.read();
      if (c == '\n' || c == '\r') {
        if (serial_buf.length() > 0) {
          handleSerialCommand(serial_buf);
          serial_buf = "";
        }
      } else {
        serial_buf += c;
      }
    }

    // 2. Neu dang o che do TU DONG (AUTO MODE)
    if (auto_mode) {
      switch (auto_step) {
        case 0:
          Serial.println("\n---> [AUTO TEST] Bat lan luot tung Relay:");
          setRelay(0, true);
          break;
        case 1:
          setRelay(1, true);
          break;
        case 2:
          setRelay(2, true);
          break;
        case 3:
          setRelay(3, true);
          break;
        case 4:
          Serial.println("---> [AUTO TEST] Tat lan luot tung Relay:");
          setRelay(0, false);
          break;
        case 5:
          setRelay(1, false);
          break;
        case 6:
          setRelay(2, false);
          break;
        case 7:
          setRelay(3, false);
          break;
        case 8:
          Serial.println("---> [AUTO TEST] Bat tat ca 4 Relay cung luc:");
          setAllRelays(true);
          break;
        case 9:
          Serial.println("---> [AUTO TEST] Tat tat ca 4 Relay cung luc:");
          setAllRelays(false);
          break;
      }

      auto_step = (auto_step + 1) % 10;
    }

    // Nghi 1 giay giua cac buoc (chia nho de doc Serial nhanh nhay)
    for (int i = 0; i < 10; i++) {
      while (Serial.available() > 0) {
        char c = (char)Serial.read();
        if (c == '\n' || c == '\r') {
          if (serial_buf.length() > 0) {
            handleSerialCommand(serial_buf);
            serial_buf = "";
          }
        } else {
          serial_buf += c;
        }
      }
      vTaskDelay(pdMS_TO_TICKS(100));
    }
  }
}
