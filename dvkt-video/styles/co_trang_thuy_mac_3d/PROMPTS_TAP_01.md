# Bộ Prompt Style Frame chuẩn cho `episodes/tap_01_vi_du` (Gemini Plus)

Dán từng prompt dưới đây vào **Gemini Plus** để tạo ảnh đồng nhất theo style `co_trang_thuy_mac_3d`. Sau khi tải về, dùng `engine/register_asset.py` để đưa vào kho `assets/` (có tùy chọn `--rembg` tách nền cục bộ).

## 1. Ảnh nền `rung_chieu_mua_thu` (16:9)
```text
2.5D semi-flat Vietnamese historical folklore illustration, subtle watercolor and ink wash texture on warm aged paper grain, muted deep indigo shadows and warm amber lantern lighting, cinematic composition, family-friendly mystical mood. Wide 16:9 scenic background of an ancient misty autumn forest path in northern Vietnam in the 18th century, warm sunset light filtering through tall trees, layered foreground/midground/background depth for 2.5D parallax, no characters in frame. No text, no calligraphy watermark, no logo, no modern clothing or buildings, no gore, no jump-scare horror.
```
Lệnh đăng ký:
```cmd
python engine/register_asset.py --kind background --id rung_chieu_mua_thu --style co_trang_thuy_mac_3d --src path\to\rung_chieu_mua_thu.png
```

## 2. Nhân vật `a_nam` (3:4, đính kèm `ref_sheet.png` sau ảnh đầu tiên)
- **`neutral`:**
```text
2.5D semi-flat Vietnamese historical folklore illustration, subtle watercolor and ink wash texture on warm aged paper grain, muted deep indigo shadows and warm amber lantern lighting, cinematic composition, family-friendly mystical mood. Waist-up character cutout of a young 22-year-old Vietnamese infantry soldier named A Nam from the 18th century Tay Son era, wearing dark indigo traditional cloth tunic, brown belt, cloth headwrap and bamboo knapsack, expression and pose: calm neutral attentive gaze facing slightly right. Clean solid neutral light-gray background for easy background removal. Aspect 3:4. No text, no calligraphy watermark, no logo, no modern clothing or buildings, no gore, no jump-scare horror.
```
- **Các biểu cảm tiếp theo:** Đính kèm ảnh `a_nam/neutral.png` và đổi phần *expression and pose* thành `tired breathing heavily while marching` (`tired`), `startled alert looking right` (`alert`), `determined brave nod` (`determined`).

## 3. Nhân vật `tieu_doi_truong` (`speak`, 3:4)
```text
2.5D semi-flat Vietnamese historical folklore illustration, subtle watercolor and ink wash texture on warm aged paper grain, muted deep indigo shadows and warm amber lantern lighting, cinematic composition, family-friendly mystical mood. Waist-up character cutout of a seasoned 38-year-old Vietnamese squad leader from the 18th century Tay Son army, dark brown and indigo lamellar vest over tunic, scarf belt, expression and pose: encouraging firm voice gesturing forward, facing slightly left. Clean solid neutral light-gray background for easy background removal. Aspect 3:4. No text, no calligraphy watermark, no logo, no modern clothing or buildings, no gore, no jump-scare horror.
```

## 4. Nhân vật `tuong_quan_nh` (`command`, 3:4)
```text
2.5D semi-flat Vietnamese historical folklore illustration, subtle watercolor and ink wash texture on warm aged paper grain, muted deep indigo shadows and warm amber lantern lighting, cinematic composition, family-friendly mystical mood. Waist-up character cutout of a heroic dignified Vietnamese general in late 18th century traditional armor with vermilion sash and dark indigo cloak, strong calm eyes, expression and pose: commanding authoritative posture pointing ahead. Clean solid neutral light-gray background for easy background removal. Aspect 3:4. No text, no calligraphy watermark, no logo, no modern clothing or buildings, no gore, no jump-scare horror.
```
