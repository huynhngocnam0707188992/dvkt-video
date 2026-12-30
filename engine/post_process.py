#!/usr/bin/env python3
import argparse
import json
import shutil
import subprocess
from pathlib import Path


def run(cmd):
    print("[ffmpeg]", " ".join(cmd))
    subprocess.run(cmd, check=True)


def export_highlights(script_path: Path, out_highlights: Path):
    script = json.loads(script_path.read_text(encoding="utf-8"))
    t = 0.0
    items = []
    for ch in script["chapters"]:
        for b in ch["beats"]:
            dur = float(b.get("duration_s", max(2.5, len(b["text"].split()) / 2.8)))
            if b.get("is_highlight"):
                items.append({
                    "chapter_id": ch["chapter_id"],
                    "beat_id": b["beat_id"],
                    "start_s": round(t, 2),
                    "end_s": round(t + dur, 2),
                    "text": b["text"]
                })
            t += dur
    out_highlights.parent.mkdir(parents=True, exist_ok=True)
    out_highlights.write_text(json.dumps(items, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[OK] Wrote {len(items)} highlight marker(s) -> {out_highlights}")


def merge_and_normalize(chapter_mp4s: list[Path], out_mp4: Path, audio_path: Path | None, upscale_1080p: bool):
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found in PATH")
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    concat_file = out_mp4.parent / "concat_list.txt"
    concat_file.write_text("\n".join(f"file '{p.resolve().as_posix()}'" for p in chapter_mp4s) + "\n", encoding="utf-8")

    merged = out_mp4.parent / "merged_raw.mp4"
    run([ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file), "-c", "copy", str(merged)])

    cmd = [ffmpeg, "-y", "-i", str(merged)]
    if audio_path and audio_path.exists():
        cmd += ["-i", str(audio_path)]

    vf = "scale=1920:1080:flags=lanczos,fps=30" if upscale_1080p else None
    if vf:
        cmd += ["-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p"]
    else:
        cmd += ["-c:v", "copy"]

    if audio_path and audio_path.exists():
        cmd += ["-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "192k", "-shortest"]
    else:
        cmd += ["-an"]

    cmd.append(str(out_mp4))
    run(cmd)
    print(f"[OK] Final video ready -> {out_mp4}")


def main():
    ap = argparse.ArgumentParser(description="Merge chapter MP4s, upscale on-twos to 1080p30, normalize -14 LUFS, export highlights.json")
    ap.add_argument("--script", required=True)
    ap.add_argument("--chapters", nargs="+", required=True)
    ap.add_argument("--audio", default=None)
    ap.add_argument("--out", required=True)
    ap.add_argument("--highlights", default=None)
    ap.add_argument("--upscale-1080p", action="store_true")
    args = ap.parse_args()

    out_p = Path(args.out)
    merge_and_normalize([Path(c) for c in args.chapters], out_p, Path(args.audio) if args.audio else None, args.upscale_1080p)
    hl_p = Path(args.highlights) if args.highlights else out_p.with_name("highlights.json")
    export_highlights(Path(args.script), hl_p)


if __name__ == "__main__":
    main()
