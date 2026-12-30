#!/usr/bin/env python3
import argparse
import json
import sys
from pathlib import Path
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent.parent


def load_json(path: Path):
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def resolve_asset(kind: str, asset_id: str, style_id: str, episode_dir: Path, registry: dict, expr: str = "neutral"):
    inputs_dir = episode_dir / "inputs"
    candidates = []
    if kind == "background":
        candidates += [inputs_dir / f"{asset_id}.png", inputs_dir / f"{asset_id}.jpg"]
    elif kind == "character":
        candidates += [
            inputs_dir / f"{asset_id}_{expr}.png",
            inputs_dir / f"{asset_id}.png",
        ]
    for p in candidates:
        if p.exists():
            return str(p)

    bucket = registry.get("backgrounds" if kind == "background" else "characters", {})
    entry = bucket.get(asset_id)
    if entry and (not entry.get("style_id") or entry["style_id"] == style_id):
        if kind == "background" and entry.get("path"):
            p = ROOT / entry["path"]
            if p.exists():
                return str(p)
        if kind == "character":
            expr_map = entry.get("expressions", {})
            rel = expr_map.get(expr) or expr_map.get("neutral") or entry.get("path")
            if rel and (ROOT / rel).exists():
                return str(ROOT / rel)
    return None


def make_prompt(prompt_tpl: dict, kind: str, subject: str, expr: str = "neutral"):
    tpl = prompt_tpl["background_template"] if kind == "background" else prompt_tpl["character_template"]
    return tpl.format(
        style_lock=prompt_tpl["style_lock"],
        subject=subject,
        outfit="Vietnamese traditional historical attire matching the episode period",
        expression=expr,
        negative=prompt_tpl["negative"],
    )


def main():
    ap = argparse.ArgumentParser(description="Validate script.json and check assets for dvkt-video")
    ap.add_argument("script", help="Path to episodes/<id>/script.json")
    ap.add_argument("--allow-placeholder", action="store_true", help="Allow missing images (emit prompts as warnings)")
    ap.add_argument("--out-matrix", help="Write GitHub Actions chapter matrix JSON to this path")
    args = ap.parse_args()

    script_path = Path(args.script).resolve()
    episode_dir = script_path.parent
    schema = load_json(ROOT / "schemas" / "script.schema.json")
    script = load_json(script_path)
    registry = load_json(ROOT / "assets" / "registry.json")

    validator = Draft202012Validator(schema)
    schema_errors = sorted(validator.iter_errors(script), key=lambda e: list(e.path))
    if schema_errors:
        print("[ERROR] script.json schema validation failed:")
        for err in schema_errors:
            loc = ".".join(str(p) for p in err.path) or "<root>"
            print(f"  - {loc}: {err.message}")
        sys.exit(1)

    style_id = script["meta"]["style_id"]
    style_dir = ROOT / "styles" / style_id
    if not style_dir.exists():
        print(f"[ERROR] Style '{style_id}' not found at {style_dir}")
        sys.exit(1)
    prompt_tpl = load_json(style_dir / "prompt_template.json")

    cast = script["cast"]
    missing_assets = []
    matrix = []

    for ch in script["chapters"]:
        cid = ch["chapter_id"]
        bg_id = ch["bg_id"]
        if not resolve_asset("background", bg_id, style_id, episode_dir, registry):
            missing_assets.append({
                "kind": "background",
                "id": bg_id,
                "prompt": make_prompt(prompt_tpl, "background", bg_id.replace("_", " "))
            })

        total_dur = 0.0
        for b in ch["beats"]:
            if b["speaker"] not in cast:
                print(f"[ERROR] Beat {cid}.{b['beat_id']} references unknown speaker '{b['speaker']}'")
                sys.exit(1)
            total_dur += float(b.get("duration_s", max(2.5, len(b["text"].split()) / 2.8)))
            for slot in b["on_screen"]:
                if not resolve_asset("character", slot["char_id"], style_id, episode_dir, registry, slot["expr"]):
                    missing_assets.append({
                        "kind": "character",
                        "id": f"{slot['char_id']}:{slot['expr']}",
                        "prompt": make_prompt(prompt_tpl, "character", slot["char_id"].replace("_", " "), slot["expr"])
                    })

        matrix.append({
            "chapter_id": cid,
            "title": ch["title"],
            "duration_s": round(total_dur, 2),
            "render_mode": script["meta"]["render_mode"]
        })

    seen = set()
    unique_missing = []
    for item in missing_assets:
        key = (item["kind"], item["id"])
        if key not in seen:
            seen.add(key)
            unique_missing.append(item)

    if unique_missing:
        level = "WARN" if args.allow_placeholder else "ERROR"
        print(f"[{level}] Missing {len(unique_missing)} asset(s) for style '{style_id}':")
        for m in unique_missing:
            print(f"  - [{m['kind']}] {m['id']}")
            print(f"    Prompt (Style Frame): {m['prompt']}")
        if not args.allow_placeholder:
            print("Tip: Add assets into episodes/<id>/inputs/ or assets/, or re-run with --allow-placeholder for V0 preview.")
            sys.exit(2)

    if args.out_matrix:
        out_p = Path(args.out_matrix)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps({"include": matrix}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"[OK] Wrote matrix JSON ({len(matrix)} chapter(s)) -> {out_p}")

    print(f"[OK] Script '{script['meta']['episode_id']}' valid ({len(matrix)} chapter(s)).")


if __name__ == "__main__":
    main()
