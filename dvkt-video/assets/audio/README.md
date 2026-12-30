# Kho Âm Thanh CC0 (`assets/audio/`)

- Khi bạn thả file nhạc CC0 vào `assets/audio/bgm/<mood>.mp3` (ví dụ `hanh_quan_tram.mp3`, `bi_an.mp3`, `tram_lang.mp3`, `cao_trao.mp3`) và điền `"path": "assets/audio/bgm/<mood>.mp3"` trong `assets/registry.json`, pipeline sẽ **ưu tiên file thật** thay vì fallback tổng hợp.
- Tương tự cho 12 SFX trong `assets/audio/sfx/<tag>.wav` (hoặc `.mp3`).
- Thứ tự ưu tiên: **Input riêng của tập (`episodes/<id>/inputs/`)** → **Kho CC0 (`assets/registry.json`)** → **Tổng hợp bằng code (`engine/procedural_sfx.py`)**.
