# TinyML - Phân loại Vi khí hậu Nhà kính (T04 & T05)

## 1. Dữ liệu huấn luyện (`dataset.csv`)
File `dataset.csv` gồm **150 mẫu** (được tạo bằng `generate_dataset.py` theo Mục 4.1 của kế hoạch):
- `Normal`: 50 mẫu ($T \in [22, 28]^\circ\text{C}$, $H \in [60, 75]\%$)
- `Heat_Stress`: 50 mẫu ($T \in [33.2, 40.0]^\circ\text{C}$, $H \in [40, 65]\%$)
- `High_Humidity_Fungus`: 50 mẫu ($T \in [18, 27]^\circ\text{C}$, $H \in [88.5, 98]\%$)

## 2. Huấn luyện trên Edge Impulse (lấy minh chứng T05)
1. Đăng nhập [edgeimpulse.com](https://edgeimpulse.com), tạo project tên `Greenhouse_Microclimate`.
2. Vào **Data acquisition** → **Upload data** → chọn `TinyML/dataset.csv`.
3. Vào **Impulse design** → thêm khối **Raw Data** + **Classification (Keras)** → bấm **Save Impulse** → **Start training**.
4. Vào **Deployment** → chọn **Arduino library** → bấm **Build** để tải file `.zip`.
5. Giải nén file `.zip` vào thư mục `YoloUNO_PlatformIO/lib/` — firmware trong `src/tinyml_task.cpp` sẽ tự nhận diện `<Greenhouse_Microclimate_inferencing.h>` và gọi `run_classifier()`.
6. Nếu chưa giải nén `.zip` từ Edge Impulse, `tinyml_task.cpp` vẫn tự chạy bộ phân loại nhúng tích hợp sẵn để suy luận trực tiếp trên YoloUNO #1.
