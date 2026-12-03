#ifndef __SERIAL_GATEWAY_TASK_H__
#define __SERIAL_GATEWAY_TASK_H__

#include <Arduino.h>

// Task B3: Đóng gói dữ liệu JSON gửi qua USB Serial cho PC Gateway (gateway.py)
// và lắng nghe lệnh JSON {"cmd":"setRelay","device":"fan","state":1} từ Gateway
void serial_gateway_task(void *pvParameters);

#endif
