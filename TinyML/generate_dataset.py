import csv
import os
import random

random.seed(42)

OUTPUT_PATH = os.path.join(os.path.dirname(__file__), "dataset.csv")

# 150 mẫu chuẩn theo mục 4.1 Kế hoạch triển khai:
# - Normal: 22..28°C, 60..75%
# - Heat_Stress: >33°C (33.2..40.0°C), 40..65%
# - High_Humidity_Fungus: 18..27°C, >88% (88.5..98.0%)
SAMPLES = []

for i in range(50):
    SAMPLES.append((round(random.uniform(22.0, 28.0), 2), round(random.uniform(60.0, 75.0), 2), "Normal"))

for i in range(50):
    SAMPLES.append((round(random.uniform(33.2, 40.0), 2), round(random.uniform(40.0, 65.0), 2), "Heat_Stress"))

for i in range(50):
    SAMPLES.append((round(random.uniform(18.0, 27.0), 2), round(random.uniform(88.5, 98.0), 2), "High_Humidity_Fungus"))

random.shuffle(SAMPLES)

with open(OUTPUT_PATH, "w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["temperature", "humidity", "label"])
    writer.writerows(SAMPLES)

print(f"Generated {len(SAMPLES)} samples -> {OUTPUT_PATH}")
