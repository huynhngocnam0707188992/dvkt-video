#!/usr/bin/env python3
import argparse
import html
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_json(path: Path):
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def resolve_asset_uri(kind: str, asset_id: str, style_id: str, episode_dir: Path, registry: dict, out_dir: Path, expr: str = "neutral"):
    inputs_dir = episode_dir / "inputs"
    candidates = []
    if kind == "background":
        candidates += [inputs_dir / f"{asset_id}.png", inputs_dir / f"{asset_id}.jpg"]
    else:
        candidates += [inputs_dir / f"{asset_id}_{expr}.png", inputs_dir / f"{asset_id}.png"]
    for p in candidates:
        if p.exists():
            return os.path.relpath(p, out_dir).replace("\\", "/")

    bucket = registry.get("backgrounds" if kind == "background" else "characters", {})
    entry = bucket.get(asset_id)
    if entry and (not entry.get("style_id") or entry["style_id"] == style_id):
        rel = None
        if kind == "background":
            rel = entry.get("path")
        else:
            expr_map = entry.get("expressions", {})
            rel = expr_map.get(expr) or expr_map.get("neutral") or entry.get("path")
        if rel and (ROOT / rel).exists():
            return os.path.relpath(ROOT / rel, out_dir).replace("\\", "/")
    return None


def compile_chapter(script_path: Path, chapter_id: str, out_path: Path, allow_placeholder: bool, timeline_path: Path | None = None):
    script = load_json(script_path)
    registry = load_json(ROOT / "assets" / "registry.json")
    episode_dir = script_path.parent
    style_id = script["meta"]["style_id"]
    css_text = (ROOT / "styles" / style_id / "theme.css").read_text(encoding="utf-8")

    chapter = next((c for c in script["chapters"] if c["chapter_id"] == chapter_id), None)
    if not chapter:
        raise ValueError(f"Chapter '{chapter_id}' not found in {script_path}")

    timing_map = {}
    if timeline_path and timeline_path.exists():
        tl = load_json(timeline_path)
        ch_tl = next((c for c in tl.get("chapters", []) if c["chapter_id"] == chapter_id), None)
        if ch_tl:
            timing_map = {b["beat_id"]: b for b in ch_tl["beats"]}

    out_path.parent.mkdir(parents=True, exist_ok=True)
    cast = script["cast"]

    bg_uri = resolve_asset_uri("background", chapter["bg_id"], style_id, episode_dir, registry, out_path.parent)
    if not bg_uri and not allow_placeholder:
        raise FileNotFoundError(f"Missing background '{chapter['bg_id']}' (use --allow-placeholder to test)")

    timeline = []
    t = 0.0
    for b in chapter["beats"]:
        tm = timing_map.get(b["beat_id"])
        if tm:
            start = float(tm["start_s"])
            dur = float(tm["duration_s"])
            end = start + dur + float(tm.get("gap_after_s", 0.0))
        else:
            start = t
            dur = float(b.get("duration_s", max(2.5, len(b["text"].split()) / 2.8)))
            end = start + dur
        t = end

        spk = cast[b["speaker"]]
        slots = []
        for s in b["on_screen"]:
            c_uri = resolve_asset_uri("character", s["char_id"], style_id, episode_dir, registry, out_path.parent, s["expr"])
            if not c_uri and not allow_placeholder:
                raise FileNotFoundError(f"Missing character '{s['char_id']}:{s['expr']}'")
            label = s["char_id"].replace("_", " ").title()
            for _, cinfo in cast.items():
                if cinfo.get("char_id") == s["char_id"]:
                    label = cinfo["display_name"]
                    break
            slots.append({
                "char_id": s["char_id"],
                "label": label,
                "expr": s["expr"],
                "pos": s["pos"],
                "depth": s["depth"],
                "uri": c_uri,
                "is_speaking": (spk.get("char_id") == s["char_id"])
            })
        timeline.append({
            "beat_id": b["beat_id"],
            "start": round(start, 3),
            "end": round(end, 3),
            "duration": round(dur, 3),
            "speaker_name": spk["display_name"],
            "speaker_role": spk["role"],
            "subtitle_color": spk.get("subtitle_color", "#F4ECE1"),
            "text": b["text"],
            "camera": b["camera"],
            "on_screen": slots,
            "is_highlight": bool(b.get("is_highlight", False))
        })

    total_duration = round(t, 3)
    bg_html = f'<img src="{html.escape(bg_uri)}" alt="bg" />' if bg_uri else f'<div class="bg-placeholder">{html.escape(chapter["bg_id"])}</div>'
    payload_json = json.dumps({"chapter_title": chapter["title"], "duration": total_duration, "beats": timeline}, ensure_ascii=False)

    doc = f"""<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8" />
  <title>{html.escape(script['meta']['title'])} - {html.escape(chapter['title'])}</title>
  <style>{css_text}</style>
</head>
<body>
  <div id="stage">
    <div id="camera">
      <div class="layer-bg">{bg_html}</div>
      <div id="chars" class="layer-chars"></div>
    </div>
    <div class="vignette"></div>
    <div id="chapter-badge">{html.escape(chapter['title'])}</div>
    <div id="subtitle-box">
      <div id="speaker-tag"></div>
      <div id="subtitle-text"></div>
    </div>
  </div>
  <script>
    const DATA = {payload_json};
    const cameraEl = document.getElementById("camera");
    const charsEl = document.getElementById("chars");
    const speakerEl = document.getElementById("speaker-tag");
    const subEl = document.getElementById("subtitle-text");
    let lastBeatId = null;

    function cameraTransform(mode, p) {{
      if (mode === "slow_push_in") return `scale(${{(1 + 0.06 * p).toFixed(4)}})`;
      if (mode === "pan_left_to_right") return `scale(1.06) translateX(${{(-2.5 + 5.0 * p).toFixed(3)}}%)`;
      if (mode === "focus_speaker_shake_light") {{
        const shake = Math.sin(p * Math.PI * 10) * (1 - p) * 0.45;
        return `scale(${{(1.03 + 0.05 * p).toFixed(4)}}) translateX(${{shake.toFixed(3)}}%)`;
      }}
      if (mode === "quick_cut_close") return `scale(${{(1.09 + 0.03 * p).toFixed(4)}})`;
      if (mode === "hero_low_angle_zoom") return `scale(${{(1.02 + 0.08 * p).toFixed(4)}}) translateY(${{(-1.2 * p).toFixed(3)}}%)`;
      return `scale(${{(1 + 0.04 * p).toFixed(4)}})`;
    }}

    function renderChars(slots) {{
      charsEl.innerHTML = slots.map((s) => {{
        const cls = `char-slot pos-${{s.pos}} depth-${{s.depth}}${{s.is_speaking ? " speaking" : ""}}`;
        const inner = s.uri
          ? `<img src="${{s.uri}}" alt="${{s.label}}" />`
          : `<div class="char-placeholder"><div class="name">${{s.label}}</div><div class="expr">${{s.expr}}</div></div>`;
        return `<div class="${{cls}}">${{inner}}</div>`;
      }}).join("");
    }}

    window.DVKT_DURATION = DATA.duration;
    window.seek = function(timeSec) {{
      const t = Math.max(0, Math.min(DATA.duration, Number(timeSec) || 0));
      let beat = DATA.beats[DATA.beats.length - 1];
      for (const b of DATA.beats) {{
        if (t >= b.start && t < b.end) {{ beat = b; break; }}
      }}
      const p = beat.duration > 0 ? Math.max(0, Math.min(1, (t - beat.start) / beat.duration)) : 0;
      cameraEl.style.transform = cameraTransform(beat.camera, p);
      if (beat.beat_id !== lastBeatId) {{
        lastBeatId = beat.beat_id;
        renderChars(beat.on_screen);
        speakerEl.textContent = beat.speaker_role === "narrator" ? "" : beat.speaker_name;
        speakerEl.style.color = beat.subtitle_color;
        subEl.style.color = beat.subtitle_color;
        subEl.textContent = beat.text;
      }}
    }};

    window.seek(0);
  </script>
</body>
</html>
"""
    out_path.write_text(doc, encoding="utf-8")
    print(f"[OK] Compiled chapter '{chapter_id}' ({total_duration:.2f}s) -> {out_path}")
    return total_duration


def main():
    ap = argparse.ArgumentParser(description="Compile one chapter into deterministic HTML for seek2mp4")
    ap.add_argument("script")
    ap.add_argument("--chapter", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--timeline", default=None, help="Optional timeline.json from audio_pipeline.py")
    ap.add_argument("--allow-placeholder", action="store_true")
    args = ap.parse_args()
    tl_p = Path(args.timeline).resolve() if args.timeline else None
    compile_chapter(Path(args.script).resolve(), args.chapter, Path(args.out).resolve(), args.allow_placeholder, tl_p)


if __name__ == "__main__":
    main()
