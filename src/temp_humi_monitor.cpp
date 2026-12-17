#include "temp_humi_monitor.h"

DHT20 dht20;

void temp_humi_monitor(void *pvParameters){
    // Khởi động I2C trên bo Yolo:UNO (SDA = GPIO 11, SCL = GPIO 12)
    Wire.begin(11, 12);
    dht20.begin();

    while (1){
        int status = dht20.read();
        float temperature = dht20.getTemperature();
        float humidity = dht20.getHumidity();

        // Kiểm tra dữ liệu cảm biến
        if (status != DHT20_OK || isnan(temperature) || isnan(humidity)) {
            Serial.println("[Sensor] Failed to read DHT20 sensor!");
        } else {
            // Cập nhật biến toàn cục để Web Server đọc
            glob_temperature = temperature;
            glob_humidity = humidity;

            // In log ra Serial Monitor
            Serial.print("[Sensor] Temperature: ");
            Serial.print(temperature, 1);
            Serial.print(" °C | Humidity: ");
            Serial.print(humidity, 1);
            Serial.println(" %");
        }

        vTaskDelay(pdMS_TO_TICKS(2000)); // Cập nhật mỗi 2 giây
    }
}
