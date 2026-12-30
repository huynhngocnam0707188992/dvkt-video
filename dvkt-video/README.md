# dvkt-video (V0) — Tool Làm Video Tự Động Cho Đại Việt Kỳ Truyện

Khung V0 biến kịch bản chuẩn `script.json` (nhiều vai: người dẫn chuyện, nhân vật chính, nhân vật phụ) thành video **16:9 dài (15 / 20 / 30 phút)** bằng HTML/Canvas + `seek2mp4` + FFmpeg trên **GitHub Actions (CPU miễn phí)**.

## Chạy thử nhanh (Local)

```bash
# 1. Cài Python dependency
pip install -r requirements.txt

# 2. Kiểm tra kịch bản + in danh sách prompt ảnh thiếu + tạo matrix JSON
python3 engine/validator.py episodes/tap_01_vi_du/script.json --allow-placeholder --out-matrix build/matrix.json

# 3. Sinh file HTML deterministic (hỗ trợ window.seek(t)) cho chương ch01
python3 engine/scene_compiler.py episodes/tap_01_vi_du/script.json --chapter ch01 --allow-placeholder --out build/ch01.html

# 4. Xem danh sách SFX tổng hợp bằng FFmpeg (fallback khi kho CC0 thiếu)
python3 engine/procedural_sfx.py --list

# 5. Render chương bằng seek2mp4 (cần Node.js >= 22.12 và ffmpeg)
npx -y seek2mp4 setup
node engine/render_chapter.mjs build/ch01.html build/ch01_raw.mp4 --mode fast_720p_on_twos --duration 24
```

## Chạy trên GitHub Actions (Public repo)

1. Push thư mục này lên repo GitHub Public (tuyệt đối **không** commit API key hay file cá nhân nhạy cảm).
2. Cài skill `seek2mp4` cho OpenCode: `npx -y seek2mp4 skill --dir skills`.
3. Vào tab **Actions** → chạy workflow `Validate and Preview` trước để xem cảnh báo thiếu asset/prompt Style Frame.
4. Khi đã đủ asset (hoặc bật `allow_placeholder: true` để test), chạy workflow `Render Episode` — từng chương sẽ render song song qua `strategy.matrix`, sau đó tự nối + chuẩn hóa `-14 LUFS` và đăng lên **GitHub Releases**.
