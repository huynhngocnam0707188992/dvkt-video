# AGENTS.md — Quy tắc cho OpenCode / FreeLLMAPI

## Mục tiêu repo
Tool làm video kể chuyện tự động **16:9 dài (15–30 phút)** cho kênh **Đại Việt Kỳ Truyện**, chạy ổn định trên CPU miễn phí (GitHub Actions + `seek2mp4` + FFmpeg).

## Nguyên tắc bắt buộc
1. **Schema trước, code sau:** Mọi kịch bản phải qua `engine/validator.py` khớp `schemas/script.schema.json`.
2. **Không hard-code đường dẫn Windows** (`D:\...`, `C:/Windows/Fonts/...`). Luôn dùng đường dẫn tương đối (`pathlib.Path`) chạy tốt trên Linux Ubuntu.
3. **Không vẽ nhân vật chi tiết bằng SVG thủ công.** Ưu tiên ảnh PNG tách nền trong `episodes/<id>/inputs/` hoặc `assets/characters/`. Khi thiếu, dùng placeholder silhouette có tên vai (`--allow-placeholder`) hoặc in prompt theo `styles/<style_id>/prompt_template.json`.
4. **Âm thanh làm ngoài trình duyệt:** `seek2mp4` không ghi Web Audio API. Toàn bộ voice, BGM (auto-ducking), SFX và chuẩn hóa `-14 LUFS` xử lý ở `engine/post_process.py` bằng FFmpeg.
5. **Render deterministic:** Mọi trang HTML do `engine/scene_compiler.py` sinh ra phải định nghĩa `window.seek(t)` để `seek2mp4` tua khung hình chính xác.
6. **Bảo mật repo Public:** Không bao giờ commit API key, PAT, mật khẩu hay voice cá nhân nhạy cảm.
