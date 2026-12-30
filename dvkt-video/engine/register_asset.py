#!/usr/bin/env python3
"""Đăng ký ảnh PNG nhân vật/bối cảnh mới vào assets/ và cập nhật registry.json.
Có tùy chọn --rembg để tự tách nền cục bộ (chỉ cần chạy 1 lần trên máy cá nhân)."""
import argparse
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_json(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def save_json(p: Path, data: dict):
    p.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def maybe_rembg(src: Path, dst: Path):
    try:
        from rembg import remove  # type: ignore
    except ImportError as exc:
        raise RuntimeError("Chưa cài rembg. Chạy: pip install rembg[cpu] hoặc bỏ cờ --rembg nếu ảnh đã tách nền.") from exc
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(remove(src.read_bytes()))


def main():
    ap = argparse.ArgumentParser(description="Register a character or background asset into assets/registry.json")
    ap.add_argument("--kind", choices=["character", "background"], required=True)
    ap.add_argument("--id", required=True, help="asset_id (e.g. a_nam or rung_chieu_mua_thu)")
    ap.add_argument("--style", required=True, help="style_id (e.g. co_trang_thuy_mac_3d)")
    ap.add_argument("--src", required=True, help="Path to source image")
    ap.add_argument("--expr", default="neutral", help="Expression name (only for character)")
    ap.add_argument("--rembg", action="store_true", help="Remove background locally using rembg")
    args = ap.parse_args()

    src_p = Path(args.src).resolve()
    if not src_p.exists():
        raise FileNotFoundError(f"Source image not found: {src_p}")

    reg_path = ROOT / "assets" / "registry.json"
    registry = load_json(reg_path)

    if args.kind == "background":
        rel = f"assets/backgrounds/{args.style}_{args.id}{src_p.suffix.lower()}"
        dst = ROOT / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_p, dst)
        registry.setdefault("backgrounds", {})[args.id] = {
            "style_id": args.style,
            "path": rel,
        }
    else:
        rel = f"assets/characters/{args.id}/{args.expr}.png"
        dst = ROOT / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if args.rembg:
            maybe_rembg(src_p, dst)
        else:
            shutil.copy2(src_p, dst)
        entry = registry.setdefault("characters", {}).setdefault(args.id, {"style_id": args.style, "expressions": {}})
        entry["style_id"] = args.style
        entry.setdefault("expressions", {})[args.expr] = rel

    save_json(reg_path, registry)
    print(f"[OK] Registered {args.kind} '{args.id}' ({args.expr}) -> {rel}")


if __name__ == "__main__":
    main()
