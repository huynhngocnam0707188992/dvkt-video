#!/usr/bin/env python3
import argparse
import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_json(path: Path):
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def apply_pronunciation(text: str, phat_am: dict) -> str:
    out = text
    for src, dst in phat_am.items():
        if src and src != dst:
            out = out.replace(src, dst)
    return out


def ffprobe_duration(path: Path) -> float:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise RuntimeError("ffprobe not found in PATH")
    res = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        check=True,
        capture_output=True,
        text=True,
    )
    return float(res.stdout.strip())


def normalize_to_wav(src: Path, dst: Path):
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found in PATH")
    dst.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [ffmpeg, "-y", "-i", str(src), "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(dst)],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def make_fake_voice_wav(dst: Path, duration_s: float, role: str):
    """Create a deterministic soft tone cue (FAKE_TTS) matching the exact beat duration."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found in PATH")
    dst.parent.mkdir(parents=True, exist_ok=True)
    freq = {"narrator": 320, "protagonist": 420, "supporting": 510}.get(role, 380)
    beep_d = min(0.18, max(0.08, duration_s * 0.2))
    # Short soft tone at beat start, then silence for the rest of duration_s
    subprocess.run(
        [
            ffmpeg, "-y",
            "-f", "lavfi", "-i", f"sine=frequency={freq}:duration={beep_d:.3f}",
            "-af", f"afade=t=in:st=0:d=0.02,afade=t=out:st={max(0.02, beep_d - 0.04):.3f}:d=0.04,volume=0.22,apad=whole_dur={duration_s:.3f}",
            "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le",
            str(dst),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def find_input_voice(beat: dict, episode_dir: Path):
    explicit = beat.get("voice_file")
    if explicit:
        for base in (episode_dir / "inputs", episode_dir, ROOT):
            p = base / explicit
            if p.exists():
                return p
    for ext in (".wav", ".mp3", ".m4a", ".ogg"):
        p = episode_dir / "inputs" / f"voice_{beat['beat_id']}{ext}"
        if p.exists():
            return p
    return None


def try_whisper_check(wav_path: Path, expected_text: str, model_size: str = "tiny"):
    try:
        from faster_whisper import WhisperModel  # type: ignore
    except ImportError:
        return {"enabled": False, "note": "faster-whisper not installed"}

    model = WhisperModel(model_size, device="cpu", compute_type="int8")
    segments, _ = model.transcribe(str(wav_path), language="vi", word_timestamps=True)
    words = []
    transcript_parts = []
    for seg in segments:
        transcript_parts.append(seg.text.strip())
        for w in (seg.words or []):
            words.append({"word": w.word.strip(), "start_s": round(w.start, 3), "end_s": round(w.end, 3)})
    return {
        "enabled": True,
        "expected": expected_text,
        "transcript": " ".join(transcript_parts).strip(),
        "words": words,
    }


def concat_wavs_with_gaps(items: list[tuple[Path, float]], out_wav: Path):
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found in PATH")
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = out_wav.parent / "_tmp_voice_concat"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    lines = []
    for idx, (wav_p, gap_s) in enumerate(items):
        lines.append(f"file '{wav_p.resolve().as_posix()}'")
        if gap_s > 0.0:
            sil = tmp_dir / f"sil_{idx:04d}.wav"
            subprocess.run(
                [
                    ffmpeg, "-y",
                    "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono",
                    "-t", f"{gap_s:.3f}",
                    "-c:a", "pcm_s16le",
                    str(sil),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            lines.append(f"file '{sil.resolve().as_posix()}'")
    list_file = tmp_dir / "concat.txt"
    list_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    subprocess.run(
        [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(list_file), "-c", "copy", str(out_wav)],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def build_audio_timeline(
    script_path: Path,
    out_timeline: Path,
    out_master_voice: Path,
    fake_tts: bool = False,
    speaker_gap_s: float = 0.0,
    run_whisper: bool = False,
    whisper_model: str = "tiny",
):
    script = load_json(script_path)
    phat_am_path = ROOT / "assets" / "audio" / "phat_am.json"
    phat_am = load_json(phat_am_path) if phat_am_path.exists() else {}
    episode_dir = script_path.parent
    cast = script["cast"]

    beats_dir = out_master_voice.parent / "voice_beats"
    beats_dir.mkdir(parents=True, exist_ok=True)

    global_t = 0.0
    chapters_out = []
    concat_items = []
    all_highlights = []

    for ch in script["chapters"]:
        ch_start = global_t
        ch_local_t = 0.0
        beats_out = []
        for idx, b in enumerate(ch["beats"]):
            spk = cast[b["speaker"]]
            clean_text = apply_pronunciation(b["text"], phat_am)
            wav_p = beats_dir / f"{ch['chapter_id']}_{b['beat_id']}.wav"

            input_voice = find_input_voice(b, episode_dir)
            voice_source = "input"
            if input_voice:
                normalize_to_wav(input_voice, wav_p)
                dur_s = round(ffprobe_duration(wav_p), 3)
            elif fake_tts:
                voice_source = "fake_tts"
                dur_s = float(b.get("duration_s", max(2.5, len(clean_text.split()) / 2.8)))
                make_fake_voice_wav(wav_p, dur_s, spk["role"])
            else:
                raise FileNotFoundError(
                    f"Missing voice audio for {ch['chapter_id']}.{b['beat_id']} "
                    f"(provide beat.voice_file / inputs/voice_{b['beat_id']}.wav or enable --fake-tts)"
                )

            whisper_info = try_whisper_check(wav_p, clean_text, whisper_model) if (run_whisper and voice_source == "input") else None

            resolved_sfx = []
            for s in b.get("sfx", []):
                offset_s = float(s.get("at_offset_s", 0.0))
                if "at_word" in s and whisper_info and whisper_info.get("words"):
                    target = s["at_word"].lower()
                    for w in whisper_info["words"]:
                        if target in w["word"].lower():
                            offset_s = float(w["start_s"])
                            break
                elif "at_word" in s and "at_offset_s" not in s:
                    # Lightweight proportional fallback when no word timestamps are available
                    pos_idx = clean_text.lower().find(s["at_word"].lower())
                    if pos_idx >= 0 and len(clean_text) > 0:
                        offset_s = round((pos_idx / len(clean_text)) * dur_s, 3)

                resolved_sfx.append({
                    "tag": s["tag"],
                    "at_global_s": round(global_t + offset_s, 3),
                    "at_chapter_s": round(ch_local_t + offset_s, 3),
                    "gain_db": float(s.get("gain_db", -6.0)),
                })

            is_last_in_ch = idx == len(ch["beats"]) - 1
            gap = 0.0 if is_last_in_ch else speaker_gap_s
            concat_items.append((wav_p, gap))

            beat_entry = {
                "beat_id": b["beat_id"],
                "speaker": b["speaker"],
                "voice_id": spk["voice_id"],
                "voice_source": voice_source,
                "start_s": round(ch_local_t, 3),
                "end_s": round(ch_local_t + dur_s, 3),
                "global_start_s": round(global_t, 3),
                "global_end_s": round(global_t + dur_s, 3),
                "duration_s": round(dur_s, 3),
                "gap_after_s": round(gap, 3),
                "sfx": resolved_sfx,
                "is_highlight": bool(b.get("is_highlight", False)),
            }
            if whisper_info:
                beat_entry["whisper"] = whisper_info
            beats_out.append(beat_entry)

            if b.get("is_highlight"):
                all_highlights.append({
                    "chapter_id": ch["chapter_id"],
                    "beat_id": b["beat_id"],
                    "start_s": round(global_t, 3),
                    "end_s": round(global_t + dur_s, 3),
                    "text": b["text"],
                })

            ch_local_t += dur_s + gap
            global_t += dur_s + gap

        chapters_out.append({
            "chapter_id": ch["chapter_id"],
            "title": ch["title"],
            "bg_id": ch["bg_id"],
            "ambient_sfx": ch.get("ambient_sfx", []),
            "start_s": round(ch_start, 3),
            "end_s": round(global_t, 3),
            "duration_s": round(ch_local_t, 3),
            "beats": beats_out,
        })

    concat_wavs_with_gaps(concat_items, out_master_voice)

    timeline = {
        "episode_id": script["meta"]["episode_id"],
        "total_duration_s": round(global_t, 3),
        "master_voice": str(out_master_voice),
        "chapters": chapters_out,
        "highlights": all_highlights,
    }
    out_timeline.parent.mkdir(parents=True, exist_ok=True)
    out_timeline.write_text(json.dumps(timeline, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[OK] Built timeline ({global_t:.2f}s, {len(chapters_out)} chapter(s)) -> {out_timeline}")
    print(f"[OK] Built master voice WAV -> {out_master_voice}")
    return timeline


def main():
    ap = argparse.ArgumentParser(description="Build multi-voice master audio and exact timeline.json")
    ap.add_argument("script", help="Path to episodes/<id>/script.json")
    ap.add_argument("--out-timeline", default="build/timeline.json")
    ap.add_argument("--out-voice", default="build/master_voice.wav")
    ap.add_argument("--fake-tts", action="store_true", help="Generate soft tone placeholders when voice files are missing")
    ap.add_argument("--speaker-gap", type=float, default=0.0, help="Silence gap between beats in seconds")
    ap.add_argument("--whisper", action="store_true", help="Run faster-whisper check on input voices (optional)")
    ap.add_argument("--whisper-model", default="tiny")
    args = ap.parse_args()

    build_audio_timeline(
        Path(args.script).resolve(),
        Path(args.out_timeline).resolve(),
        Path(args.out_voice).resolve(),
        fake_tts=args.fake_tts,
        speaker_gap_s=args.speaker_gap,
        run_whisper=args.whisper,
        whisper_model=args.whisper_model,
    )


if __name__ == "__main__":
    main()
