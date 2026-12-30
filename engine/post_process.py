#!/usr/bin/env python3
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))
import procedural_sfx  # noqa: E402


def run(cmd):
    print("[ffmpeg]", " ".join(str(c) for c in cmd))
    subprocess.run([str(c) for c in cmd], check=True)


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def resolve_sfx_wav(tag: str, registry: dict, episode_dir: Path, cache_dir: Path, duration_s: float = 1.5) -> Path:
    for ext in (".wav", ".mp3", ".ogg"):
        p = episode_dir / "inputs" / f"sfx_{tag}{ext}"
        if p.exists():
            return p
    sfx_reg = registry.get("audio", {}).get("sfx", {})
    entry = sfx_reg.get(tag, {})
    if entry.get("path") and (ROOT / entry["path"]).exists():
        return ROOT / entry["path"]
    recipe = entry.get("recipe", "soft_thud")
    out_wav = cache_dir / f"sfx_{tag}.wav"
    if not out_wav.exists():
        procedural_sfx.generate(recipe, out_wav, duration=duration_s)
    return out_wav


def resolve_bgm_path(script: dict, registry: dict, episode_dir: Path, cache_dir: Path, total_duration_s: float) -> Path | None:
    bgm_plan = script.get("bgm_plan", [])
    if bgm_plan:
        first = bgm_plan[0]
        inp = first.get("input_file")
        if inp:
            for base in (episode_dir / "inputs", episode_dir, ROOT):
                p = base / inp
                if p.exists():
                    return p
        mood = first.get("mood")
        bgm_reg = registry.get("audio", {}).get("bgm", {})
        if mood and mood in bgm_reg and bgm_reg[mood].get("path"):
            p = ROOT / bgm_reg[mood]["path"]
            if p.exists():
                return p
    # Subtle procedural ambient bed so long-form videos always have clean atmosphere even without CC0 files yet
    amb_wav = cache_dir / "bgm_ambient_fallback.wav"
    procedural_sfx.generate("wind_forest", amb_wav, duration=max(2.0, total_duration_s))
    return amb_wav


def mix_full_audio(
    script_path: Path,
    timeline: dict,
    voice_wav: Path,
    out_audio_wav: Path,
    bgm_override: Path | None = None,
    bgm_volume_db: float = -16.0,
):
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found in PATH")
    script = load_json(script_path)
    registry = load_json(ROOT / "assets" / "registry.json")
    episode_dir = script_path.parent
    total_dur = float(timeline["total_duration_s"])
    cache_dir = out_audio_wav.parent / "_audio_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)

    bgm_path = bgm_override if (bgm_override and bgm_override.exists()) else resolve_bgm_path(script, registry, episode_dir, cache_dir, total_dur)

    sfx_events = []
    for ch in timeline["chapters"]:
        for b in ch["beats"]:
            for s in b.get("sfx", []):
                sfx_wav = resolve_sfx_wav(s["tag"], registry, episode_dir, cache_dir)
                sfx_events.append((sfx_wav, float(s["at_global_s"]), float(s.get("gain_db", -6.0))))

    inputs = ["-i", str(voice_wav)]
    filter_parts = [
        "[0:a]aresample=48000,aformat=channel_layouts=stereo[voice_raw]",
        "[voice_raw]asplit=2[voice_main][voice_sc]",
    ]
    next_idx = 1

    # BGM input with loop + volume + sidechain ducking keyed by voice
    mix_labels = ["[voice_main]"]
    if bgm_path and bgm_path.exists():
        inputs += ["-stream_loop", "-1", "-i", str(bgm_path)]
        bgm_idx = next_idx
        next_idx += 1
        filter_parts.append(
            f"[{bgm_idx}:a]atrim=0:{total_dur:.3f},asetpts=PTS-STARTPTS,"
            f"aresample=48000,aformat=channel_layouts=stereo,volume={bgm_volume_db:.1f}dB[bgm_raw]"
        )
        filter_parts.append(
            "[bgm_raw][voice_sc]sidechaincompress=threshold=0.03:ratio=6:attack=25:release=350[bgm_duck]"
        )
        mix_labels.append("[bgm_duck]")
    else:
        filter_parts.append("[voice_sc]anullsink")

    # SFX events placed at exact millisecond timestamps
    for i, (sfx_p, at_s, gain_db) in enumerate(sfx_events):
        inputs += ["-i", str(sfx_p)]
        idx = next_idx
        next_idx += 1
        delay_ms = max(0, int(round(at_s * 1000)))
        lbl = f"[sfx{i}]"
        filter_parts.append(
            f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo,volume={gain_db:.1f}dB,"
            f"adelay={delay_ms}|{delay_ms}{lbl}"
        )
        mix_labels.append(lbl)

    n_mix = len(mix_labels)
    filter_parts.append(
        f"{''.join(mix_labels)}amix=inputs={n_mix}:duration=first:normalize=0,"
        f"loudnorm=I=-14:TP=-1.5:LRA=11[outa]"
    )

    out_audio_wav.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg, "-y", *inputs,
        "-filter_complex", ";".join(filter_parts),
        "-map", "[outa]",
        "-t", f"{total_dur:.3f}",
        "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
        str(out_audio_wav),
    ]
    run(cmd)
    print(f"[OK] Mixed audio (voice + ducked BGM + {len(sfx_events)} SFX, -14 LUFS) -> {out_audio_wav}")
    return out_audio_wav


def export_highlights(script_path: Path, out_highlights: Path, timeline: dict | None = None):
    if timeline and "highlights" in timeline:
        items = timeline["highlights"]
    else:
        script = load_json(script_path)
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
                        "text": b["text"],
                    })
                t += dur
    out_highlights.parent.mkdir(parents=True, exist_ok=True)
    out_highlights.write_text(json.dumps(items, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[OK] Wrote {len(items)} highlight marker(s) -> {out_highlights}")


def merge_and_render(chapter_mp4s: list[Path], out_mp4: Path, mixed_audio_wav: Path | None, upscale_1080p: bool):
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found in PATH")
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    concat_file = out_mp4.parent / "concat_list.txt"
    concat_file.write_text("\n".join(f"file '{p.resolve().as_posix()}'" for p in chapter_mp4s) + "\n", encoding="utf-8")

    merged = out_mp4.parent / "merged_raw.mp4"
    run([ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file), "-c", "copy", str(merged)])

    cmd = [ffmpeg, "-y", "-i", str(merged)]
    if mixed_audio_wav and mixed_audio_wav.exists():
        cmd += ["-i", str(mixed_audio_wav)]

    if upscale_1080p:
        cmd += ["-vf", "scale=1920:1080:flags=lanczos,fps=30", "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p"]
    else:
        cmd += ["-c:v", "copy"]

    if mixed_audio_wav and mixed_audio_wav.exists():
        cmd += ["-c:a", "aac", "-b:a", "192k", "-shortest"]
    else:
        cmd += ["-an"]

    cmd.append(str(out_mp4))
    run(cmd)
    print(f"[OK] Final video ready -> {out_mp4}")


def main():
    ap = argparse.ArgumentParser(description="Merge chapter MP4s, mix voice+BGM ducking+SFX (-14 LUFS), upscale 1080p30, export highlights.json")
    ap.add_argument("--script", required=True)
    ap.add_argument("--chapters", nargs="+", required=True)
    ap.add_argument("--timeline", default=None, help="timeline.json from audio_pipeline.py")
    ap.add_argument("--voice", default=None, help="master_voice.wav from audio_pipeline.py")
    ap.add_argument("--bgm", default=None, help="Optional BGM override file")
    ap.add_argument("--bgm-db", type=float, default=-16.0)
    ap.add_argument("--out", required=True)
    ap.add_argument("--highlights", default=None)
    ap.add_argument("--upscale-1080p", action="store_true")
    args = ap.parse_args()

    script_p = Path(args.script).resolve()
    out_p = Path(args.out).resolve()
    timeline = load_json(Path(args.timeline)) if (args.timeline and Path(args.timeline).exists()) else None

    mixed_wav = None
    if timeline and args.voice and Path(args.voice).exists():
        mixed_wav = out_p.parent / "mixed_audio_lufs14.wav"
        mix_full_audio(
            script_p,
            timeline,
            Path(args.voice).resolve(),
            mixed_wav,
            Path(args.bgm).resolve() if args.bgm else None,
            args.bgm_db,
        )

    merge_and_render([Path(c) for c in args.chapters], out_p, mixed_wav, args.upscale_1080p)
    hl_p = Path(args.highlights) if args.highlights else out_p.with_name("highlights.json")
    export_highlights(script_p, hl_p, timeline)


if __name__ == "__main__":
    main()
